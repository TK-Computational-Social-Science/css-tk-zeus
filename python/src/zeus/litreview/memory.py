"""The literature review of Gena's and Levi's diagram (19 Dec 2026), around a MemoryWiki:

    HyDE search      the model writes hypothetical abstracts of the papers it wants; searches are run with them
                     and the pool is ranked by closeness to them (Gao et al. 2022, "Precise Zero-Shot Dense
                     Retrieval without Relevance Labels", arXiv:2212.10496)
    retrieve         the initial paper set: the closest papers, with the workflow's own papers as seeds
    queries          supporting and opposing queries, written from what the initial set claims
    expand           the papers those queries find are added, marked by the side that found them
    update wiki      the papers go into the memory map (evidence rows) and into its wiki: a new map and wiki
                     are created, an existing one is expanded (Gena's tools/map_build/wiki.py)
    dream            the wiki is restructured (Gena's tools/map_build/dream.py)

The first four stages are this module's own and run anywhere (mock model and stand-in searches in the tests).
The last two call Gena's scripts unchanged, in a work folder next to the map, with the model keys those
scripts read (SCICLOUD_API_KEY or BIFROST_VIRTUAL_KEY); without them the commands are written to
wiki_todo.json and the stages are reported as skipped, so nothing pretends to have run.

    python -m zeus.litreview.memory --subject "..." --keywords a b c --out <folder> [--map <map folder>]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import llm, s2
from .cache import search_cache
from .clustering import embed_texts
from .llm import obj_schema, str_array
from .studies import dedupe_studies
from .util import env, message, na, s

VERSION = 1
N_HYDE = dict(fast=3, middle=5, slow=8)          # hypothetical abstracts
KEEP = dict(fast=100, middle=300, slow=600)      # papers in the initial set
PER_QUERY = dict(fast=30, middle=60, slow=100)   # papers per supporting/opposing query
REPO = Path(__file__).resolve().parents[4]
MAP_BUILD = REPO / "tools" / "map_build"
GENA_FILES = ("wiki.py", "dream.py", "derive_structure.py", "lit_search.py", "map_records.py", "publish_map.py", "texts.py",
              "workflow_dirs.py")
GENA_KEYS = ("SCICLOUD_API_KEY", "BIFROST_VIRTUAL_KEY", "BIFROST_API_KEY")
LIBRARIAN = "You are an expert research librarian in the social and behavioral sciences."
RESULT_TO_EFFECT = {"increases": "increases outcome", "decreases": "reduces outcome", "null": "null", "mixed/conditional": "mixed/conditional"}


# ------------------------------------------------------------------ 1-2. HyDE search and the initial set
def hyde(subject: str, keywords, out: Path, tier="fast", seeds: pd.DataFrame | None = None) -> dict:
    """Hypothetical abstracts, the searches run with them, and the initial set ranked by closeness to them."""
    out.mkdir(parents=True, exist_ok=True)
    n = N_HYDE[tier]
    gen = llm.generate_cached(
        out / "hyde.json", based_on=dict(version=VERSION, subject=subject, keywords=list(keywords), n=n), system=LIBRARIAN,
        prompt=(f"A researcher reviews the literature on the subject below. Write {n} abstracts of papers that WOULD answer it well, as they would "
                "appear in a social-science journal: varied designs (survey experiment, panel, field experiment, review), populations and "
                "outcomes, 120-180 words each, in the vocabulary the literature uses. They are search probes, not facts: do not cite or "
                "name real papers. Also give 6-12 exact search phrases (2-4 words, lowercase) that such papers use.\n\n"
                f"Subject: {subject}\nKeywords given: {', '.join(keywords) or '(none)'}"),
        schema=obj_schema(dict(abstracts=str_array("Hypothetical abstracts, one per string"),
                               phrases=str_array("Exact search phrases the literature uses"))))
    abstracts = [a for a in gen.get("abstracts") or [] if s(a).strip()][:n]
    phrases = list(dict.fromkeys([*map(str.lower, keywords), *(p.lower() for p in gen.get("phrases") or [])]))
    cached = search_cache(out / "search_cache", dict(version=VERSION, abstracts=abstracts, phrases=phrases))
    found = [cached(f"hyde_{i + 1}", lambda a=a, i=i: s2.search_relevant(" ".join(s2.keywords(a, n=10)), max_results=100).assign(src=f"hyde_{i + 1}"))
             for i, a in enumerate(abstracts)]
    if phrases:
        found.append(cached("phrases", lambda: s2.search_bulk(s2.phrase_query(phrases), max_results=500).assign(src="phrases")))
    if seeds is not None and len(seeds):
        found.append(seeds.drop(columns=[c for c in ("found_by", "src") if c in seeds]).assign(src="workflow"))
    pool = s2.merge_found(*[f for f in found if len(f)]) if any(len(f) for f in found) else s2.empty()
    pool = pool[pool["abstract"].notna()] if len(pool) else pool
    if len(pool):
        pool = dedupe_studies(pool.reset_index(drop=True))
        docs = [(s(t) + " " + s(a))[:2000] for t, a in zip(pool["title"], pool["abstract"])]
        pool["closeness"] = closeness(abstracts or [subject], docs)
        pool = pool.sort_values("closeness", ascending=False, kind="stable").reset_index(drop=True)
    initial = pool.head(KEEP[tier]).copy()
    s2.save_csv(pool, out / "hyde_pool.csv")
    s2.save_csv(initial, out / "initial_papers.csv")
    message(f"  HyDE: {len(abstracts)} hypothetical abstracts, {len(phrases)} phrases; {len(pool)} papers found, {len(initial)} in the initial set")
    return dict(abstracts=abstracts, phrases=phrases, pool=pool, initial=initial)


def closeness(probes, docs) -> np.ndarray:
    """Highest closeness of each document to any probe: embeddings if configured, else word overlap."""
    if not docs:
        return np.array([])
    emb = embed_texts([*probes, *docs])
    if emb is not None:
        emb = emb / np.maximum(np.sqrt((emb ** 2).sum(axis=1, keepdims=True)), 1e-12)
        return (emb[len(probes):] @ emb[:len(probes)].T).max(axis=1)
    return np.vstack([s2.text_similarity(p, docs) for p in probes]).max(axis=0)


# ------------------------------------------------------------------ 3-4. supporting and opposing queries, expansion
def queries(subject: str, initial: pd.DataFrame, out: Path, n_show=40) -> dict:
    """What the initial set claims, and the queries that would find support for it and evidence against it."""
    lines = [f"- {s(t)} ({'n.d.' if na(y) else int(y)}): {s(a)[:300]}" for t, y, a in zip(initial["title"], initial["year"], initial["abstract"])][:n_show]
    return llm.generate_cached(
        out / "queries.json", based_on=dict(version=VERSION, subject=subject, papers=list(initial["paperId"][:n_show])), system=LIBRARIAN,
        prompt=(f"Subject: {subject}\n\nThe closest papers found so far:\n" + "\n".join(lines) + "\n\n"
                "Fields:\n- claims: the 3-6 main claims these papers make about the subject, one sentence each.\n"
                "- supporting: 4-8 search queries (4-10 words) for further evidence FOR those claims: replications, meta-analyses, "
                "other populations and designs.\n"
                "- opposing: 4-8 search queries (4-10 words) for evidence AGAINST them: null results, reversed effects, failed "
                "replications, boundary conditions, critiques of the measures or designs."),
        schema=obj_schema(dict(claims=str_array("Main claims of the initial set"), supporting=str_array("Queries for supporting evidence"),
                               opposing=str_array("Queries for opposing evidence"))))


def expand(q: dict, initial: pd.DataFrame, out: Path, tier="fast") -> pd.DataFrame:
    """The papers the supporting and opposing queries find, added to the initial set; found_by names the side."""
    cached = search_cache(out / "expand_cache", dict(version=VERSION, supporting=q.get("supporting"), opposing=q.get("opposing")))
    found = []
    for side in ("supporting", "opposing"):
        for i, qq in enumerate(q.get(side) or []):
            d = cached(f"{side}_{i + 1}", lambda qq=qq: s2.search_relevant(qq, max_results=PER_QUERY[tier]))
            if len(d):
                found.append(d.assign(found_by=side, query=qq))
    new = pd.concat(found, ignore_index=True) if found else s2.empty().assign(found_by=pd.Series(dtype=object))
    new = new[~new["paperId"].isin(set(initial["paperId"]))].drop_duplicates("paperId") if len(new) else new
    new = new[new["abstract"].notna()] if len(new) else new
    allp = pd.concat([initial.assign(side="initial"), new.assign(side=new["found_by"])], ignore_index=True) if len(new) else initial.assign(side="initial")
    s2.save_csv(allp, out / "expanded_papers.csv")
    n_sup = int((new["found_by"] == "supporting").sum()) if len(new) else 0
    message(f"  expand: {n_sup} papers from supporting and {len(new) - n_sup} from opposing queries added to {len(initial)}")
    return allp


# ------------------------------------------------------------------ 5. the memory map and its wiki
def _short(authors, year) -> str:
    a = s(authors).split(";")
    first = a[0].strip().split(" ")[-1] if a and a[0].strip() else "Anon."
    return f"{first}{' et al.' if len(a) > 1 else ''} ({'n.d.' if na(year) else int(float(year))})"


def evidence_rows(papers: pd.DataFrame, coded: dict | None = None, source="literature review") -> list[dict]:
    """Rows of a memory map (zeus.memory_map) for papers; a paper the workflow coded carries its first finding."""
    coded = coded or {}
    rows = []
    for r in papers.itertuples(index=False):
        c = coded.get(r.paperId) or {}
        ex = (c.get("explanations") or c.get("effects") or [{}])[0]
        finding = s(ex.get("finding")) or s(getattr(r, "key_finding", "")) or s(r.abstract)[:400]
        if not finding.strip() or not s(r.title).strip():
            continue
        side = s(getattr(r, "side", ""))
        rows.append(dict(title=s(r.title), year=None if na(r.year) else int(float(r.year)), venue=s(getattr(r, "venue", "")), doi=s(getattr(r, "doi", "")) or None,
                         citations=None if na(getattr(r, "citations", None)) else int(float(r.citations)), short=_short(getattr(r, "authors", ""), r.year),
                         abstract=s(r.abstract), finding=finding, mechanism=s(ex.get("predictor_as_studied")),
                         design=s(c.get("design")) or s(getattr(r, "design", "")) or "unclear",
                         effect=RESULT_TO_EFFECT.get(s(ex.get("result")), s(getattr(r, "direction", "")) or "not reported"),
                         role="contradict" if side == "opposing" else "background", read="abstract", paperId=r.paperId,
                         found_by=s(getattr(r, "found_by", "")) or side, source=source))
    return rows


def ensure_map(map_dir: Path, inputs: dict, rows: list[dict], source="zeus.litreview.memory") -> dict:
    """Create the memory map from `rows`, or add the rows it does not have yet. Returns what was added."""
    from zeus import memory_map as MM
    map_dir = Path(map_dir)
    if not (map_dir / "evidence.json").exists():
        map_dir.mkdir(parents=True, exist_ok=True)
        ev = [dict(r, ref=f"E{i + 1}", claims=[], sections=[], added=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), added_by=source)
              for i, r in enumerate(rows)]
        if not ev:
            raise ValueError("no usable papers to start a memory map with")
        doc = dict(domain=inputs.get("concept"), built=dt.date.today().isoformat(), source_table="zeus.litreview", claims={}, claim_titles={},
                   sections={}, stats={}, evidence=ev)
        bad = MM.check_memory_map(doc)
        if bad:
            raise ValueError("memory map not usable: " + "; ".join(bad[:5]))
        (map_dir / "evidence.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
        (map_dir / "concept.json").write_text(json.dumps(inputs, indent=1, ensure_ascii=False), encoding="utf-8")
        return dict(created=True, added=[r["ref"] for r in ev], skipped=[])
    got = MM.add_evidence(map_dir, rows, source) if rows else dict(added=[], skipped=[])
    return dict(created=False, **got)


def gena_workdir(map_dir: Path, inputs: dict) -> Path:
    """A work folder for Gena's scripts next to the map: copies of tools/map_build and of zeus' map modules (copies, not links: the
    scripts find concept.json, study.yaml and their caches next to their own resolved path), the concept and a study.yaml."""
    import shutil

    import yaml
    w = Path(map_dir).parent / f".{Path(map_dir).name}_work"
    w.mkdir(parents=True, exist_ok=True)
    for f in sorted(MAP_BUILD.glob("*.py")) + [REPO / "python" / "src" / "zeus" / "memory_map.py", REPO / "python" / "src" / "zeus" / "map_search.py"]:
        if f.exists():
            shutil.copy2(f, w / f.name)
    (w / "concept.json").write_text(json.dumps(inputs, indent=1, ensure_ascii=False), encoding="utf-8")
    item = inputs.get("survey_item") or {}
    if not (w / "scope.py").exists():         # the topic of the folder, as tools/map_build/scopes/*.py give it; written once, may be edited
        (w / "scope.py").write_text(scope_py(Path(map_dir).name, inputs), encoding="utf-8")
    (w / "study.yaml").write_text(yaml.safe_dump(dict(dv_name=inputs.get("concept"), concept_definition=inputs.get("definition"),
                                                      goal=inputs.get("desired_direction"), survey_question=item.get("question"),
                                                      response_options=[o.get("label") for o in item.get("response_options") or []])), encoding="utf-8")
    return w


def scope_py(name: str, inputs: dict) -> str:
    """A scope file for Gena's scripts (the form of tools/map_build/scopes/*.py) from the workflow's inputs. Only the wiki and the dream
    use it here; the searches of lit_search.py are not run, so the query lists stay empty."""
    c, d = inputs.get("concept") or name, inputs.get("definition") or ""
    v = dict(NAME=name, TITLE=c, DOMAIN=c, PURPOSE=f"Memory for a research harness that proposes and grades survey experiments on {c}.",
             QUERIES=[], OA_QUERIES=[], SEEDS=[], HOP=[], EXTRA_DOIS=[], CLAIMS={}, CLAIM_TITLES={}, PROFILE=f"{c}: {d}", SECTIONS=[],
             CORE=r"|".join(re.escape(w) for w in re.findall(r"[a-z]{5,}", c.lower())[:6]) or ".",
             SCREEN_SYS="You screen papers for a literature review in the social sciences. Use ONLY the title and abstract given. Output only a JSON list.",
             RELEVANCE_LINE=f"relevance 3 = directly about {c}; 2 = closely related; 1 = tangential; 0 = unrelated.",
             FT_SYS="You extract findings from a social science paper's full text. Use ONLY the text given. Output only a JSON list.",
             SYN_SYS="You write a literature brief for a research team in the social sciences. Plain, very simple words. Use ONLY the entries given.",
             SYNTH_INTRO=f"This brief is the narrative part of a literature memory map on {c} ({d}).", SYNTH_SECTIONS=[],
             EVIDENCE_TOPIC=c, EVIDENCE_MEASURES=f"how {c} or the treatment is measured", EVIDENCE_REL=f"3 = a central finding about {c}; 0 = unrelated")
    return (f'"""Scope of the memory map {name}, written by zeus.litreview.memory from the workflow inputs ({dt.date.today()})."""\n'
            + "".join(f"{k} = {v_!r}\n" for k, v_ in v.items()))


def gena_ready() -> bool:
    return any(os.environ.get(k, "").strip() for k in GENA_KEYS) or bool(env("MAP_FORCE"))


def _run_gena(cmd: list[str], cwd: Path, log: Path) -> dict:
    message("  running " + " ".join(cmd[1:]))
    with open(log, "a", encoding="utf-8") as fh:
        rc = subprocess.run(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT).returncode
    return dict(status="ok" if rc == 0 else "failed", returncode=rc, command=" ".join(cmd[1:]), log=str(log))


def update_wiki(map_dir: Path, inputs: dict, papers: list[dict], out: Path, run=None) -> dict:
    """Expand the wiki with the papers (take_in), or create it when the map has none (build, from the newest dream)."""
    map_dir = Path(map_dir)
    pf = out / "wiki_papers.json"
    pf.write_text(json.dumps([{k: p.get(k) for k in ("title", "year", "doi", "venue", "abstract") if p.get(k) is not None}
                              | dict(authors=p.get("short", "")) for p in papers], indent=1, ensure_ascii=False), encoding="utf-8")
    has_wiki = (map_dir / "wiki" / "index.md").exists()
    has_dream = any(map_dir.glob("dreams/*/dream.json"))
    if has_wiki:
        what = ["wiki.py", str(map_dir.resolve()), "take_in", str(pf.resolve())]
    elif has_dream:
        what = ["wiki.py", str(map_dir.resolve()), "build"]
    else:                     # a new map: the first dream plans the pages, then the wiki is built from it
        what = ["dream.py", str(map_dir.resolve())]
    return _gena(map_dir, inputs, what, out, run, then_build=not has_wiki and not has_dream)


def dream(map_dir: Path, inputs: dict, out: Path, run=None) -> dict:
    return _gena(Path(map_dir), inputs, ["dream.py", str(Path(map_dir).resolve())], out, run)


def _gena(map_dir, inputs, what, out, run, then_build=False) -> dict:
    todo_f = out / "wiki_todo.json"
    w = gena_workdir(map_dir, inputs)
    cmds = [what] + ([["wiki.py", str(map_dir.resolve()), "build"]] if then_build else [])
    if not gena_ready() and run is None:
        todo = json.loads(todo_f.read_text()) if todo_f.exists() else []
        todo += [dict(cwd=str(w), command="python3 " + " ".join(c)) for c in cmds]
        todo_f.write_text(json.dumps(todo, indent=1), encoding="utf-8")
        message(f"  skipped (Gena's scripts need {' or '.join(GENA_KEYS[:2])}): the commands are in {todo_f}")
        return dict(status="skipped", reason="no model key for tools/map_build", commands=[" ".join(c) for c in cmds], todo=str(todo_f))
    runner = run or _run_gena
    res = {}
    for c in cmds:
        res = runner([sys.executable, *c], w, out / "wiki.log")
        if res.get("status") != "ok":
            break
    return res


# ------------------------------------------------------------------ the whole chain
def lit_review(subject: str, keywords, out, inputs: dict, map_dir=None, tier="fast", seeds=None, coded=None, wiki=True,
               dream_after=False, run=None) -> dict:
    """HyDE search -> initial set -> supporting/opposing queries -> expand -> update or create the MemoryWiki -> (dream)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stages = {}
    message("\n[M1/6] HyDE search")
    h = hyde(subject, list(keywords), out, tier=tier, seeds=seeds)
    stages["hyde"] = dict(n_abstracts=len(h["abstracts"]), n_found=len(h["pool"]), n_initial=len(h["initial"]))
    message("\n[M2-3/6] Supporting and opposing queries")
    q = queries(subject, h["initial"], out) if len(h["initial"]) else dict(claims=[], supporting=[], opposing=[])
    stages["queries"] = dict(n_supporting=len(q.get("supporting") or []), n_opposing=len(q.get("opposing") or []))
    message("\n[M4/6] Expanding the set")
    allp = expand(q, h["initial"], out, tier=tier) if len(h["initial"]) else h["initial"]
    stages["expand"] = {k: int((allp["side"] == k).sum()) if len(allp) else 0 for k in ("initial", "supporting", "opposing")}
    rows = evidence_rows(allp, coded) if len(allp) else []
    if map_dir:
        message("\n[M5/6] Updating the memory map and its wiki")
        got = ensure_map(Path(map_dir), inputs, rows)
        stages["map"] = dict(created=got["created"], added=len(got["added"]), skipped=len(got["skipped"]), path=str(map_dir))
        if wiki:
            added = set(got["added"])
            from zeus import memory_map as MM
            new_rows = [r for r in MM.load_memory_map(map_dir)["evidence"] if r["ref"] in added]
            stages["wiki"] = update_wiki(Path(map_dir), inputs, new_rows, out, run=run)
        if dream_after:
            message("\n[M6/6] Dream")
            stages["dream"] = dream(Path(map_dir), inputs, out, run=run)
    result = dict(step="memory", created=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), version=VERSION, tier=tier, subject=subject,
                  keywords=list(keywords), claims=q.get("claims") or [], stages=stages, n_papers=len(allp),
                  files=dict(papers="expanded_papers.csv", initial="initial_papers.csv", hyde="hyde.json", queries="queries.json"))
    (out / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.litreview.memory", description=__doc__.split("\n\n")[0])
    ap.add_argument("--subject", required=True)
    ap.add_argument("--keywords", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--map", default=None, help="memory map folder (created when missing)")
    ap.add_argument("--inputs", default=None, help="outcome.json of the workflow (concept, definition, survey item)")
    ap.add_argument("--tier", default="fast", choices=("fast", "middle", "slow"))
    ap.add_argument("--work", default=".", help="folder with the credentials (.key, .env)")
    ap.add_argument("--dream", action="store_true", help="dream after the wiki is updated")
    a = ap.parse_args(argv)
    s2.FOLDER = str(Path(a.work).resolve())
    llm.setup(Path(a.work).resolve(), log_file=Path(a.out) / "calls.jsonl")
    inputs = json.loads(Path(a.inputs).read_text(encoding="utf-8")) if a.inputs else dict(concept=a.subject, definition=a.subject)
    r = lit_review(a.subject, a.keywords, a.out, inputs, map_dir=a.map, tier=a.tier, dream_after=a.dream)
    message(json.dumps(r["stages"], indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
