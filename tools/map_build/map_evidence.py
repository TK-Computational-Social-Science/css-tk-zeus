#!/usr/bin/env python3
"""Evidence rows of a literature memory map (the second step of the build; see README.md next to this file).

Turns the verified rows of the lit search (out/LIT_SEARCH_<name>_*_table.json) into structured evidence for a research
harness that creates and grades proposals: what each paper finds, by what mechanism, with what design, data and
measures, how large the effect is, and which limitation or open question it states. Writes memory_map/evidence.json and
memory_map/references.bib (one BibTeX entry per row, keyed by the row's ref, E1, E2, ...). Text model: the same as the
search (GLM-5.3; MiniMax-M3.1 only when GLM fails). Papers are asked in batches; papers a cut-off answer leaves out are
asked again in halves. Nothing is added that the abstract or the full-text findings do not state.

Usage: python3 map_evidence.py   (from the map's work folder, with the keys in the environment; build.sh does both)
"""
import ast, glob, json, os, re, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scope as SC
import lit_search as LS

OUT = HERE / "memory_map" / "evidence.json"
BIB = HERE / "memory_map" / "references.bib"
WORKERS = int(os.environ.get("MAP_EV_WORKERS", "4"))
BATCH = int(os.environ.get("MAP_EV_BATCH", "10"))
DESIGNS = ["survey experiment", "field or lab experiment", "natural or quasi-experiment", "panel", "cross-sectional survey",
           "cross-national comparison", "measurement validation", "meta-analysis", "review or theory", "text or behavioural data",
           "qualitative", "other"]
ROLES = ("support", "threat", "contradict", "background")


def as_list(v):
    if isinstance(v, list):
        return v
    try:
        x = ast.literal_eval(v) if isinstance(v, str) and v.strip().startswith("[") else None
    except (ValueError, SyntaxError):
        x = None
    return x if isinstance(x, list) else ([] if not v else [v])


def clean(v):
    """A text field of the model: None for null-like answers, else one line."""
    if v is None or isinstance(v, (list, dict)) and not v:
        return None
    if isinstance(v, (list, dict)):
        v = json.dumps(v, ensure_ascii=False)
    v = " ".join(str(v).split())
    return None if v.lower() in ("", "null", "none", "n/a", "not stated", "not specified") else v


def stated_years_only(text, source):
    """The evidence model tends to add the publication year (or the year before) as the year of the data. A year that the paper's
    own text does not contain is removed from the data field, with its clause when nothing else is left in it."""
    if not text:
        return text, 0
    bad = [y for y in set(re.findall(r"\b(?:1[89]|20)\d\d\b", text)) if y not in source]
    if not bad:
        return text, 0
    kept = []
    for part in re.split(r";\s*", text):
        q = part
        for y in bad:
            q = re.sub(r"(?:[,(]?\s*\b(?:fielded|conducted|collected|surveyed|carried out|data)?\s*(?:in|from|during|of|for|between|until|since|to|and)?\s*)?[-–—]?\s*\b" + y + r"\b\)?", "", q)
        q = re.sub(r"\s+", " ", q).strip(" ,.;:-–—")
        q = re.sub(r"\b(?:in|from|during|of|for|between|until|since|to|and)$", "", q).strip(" ,.;:-–—")
        if q == part.strip(" ,.;:-–—") or len(q) >= 8:
            kept.append(q)
    out = "; ".join(k for k in kept if k)
    return (out or None), 1


def main():
    OUT.parent.mkdir(exist_ok=True)
    tab = sorted(glob.glob(str(HERE / "out" / f"LIT_SEARCH_{SC.NAME}_*_table.json")))[-1]
    rows = [r for r in json.load(open(tab)) if r.get("verified") and (r.get("rel") or 0) >= 2]
    papers, P = {}, []
    for r in rows:
        doi = (r.get("doi") or "").lower()
        pid = r.get("s2") or ("doi:" + doi if doi else "title:" + LS.tkey(r))
        if pid in papers:
            continue
        ft = [f.get("finding") for f in as_list(r.get("ft_findings")) if isinstance(f, dict) and f.get("finding")]
        text = (r.get("abstract") or "")[:1600] + ("\nFindings read in the full text: " + " | ".join(ft[:6]) if ft else "")
        papers[pid] = {"id": pid, "tag": f"P{len(P) + 1:03d}", "title": r["title"], "year": r.get("year"), "venue": r.get("cr_venue") or r.get("venue"),
                       "citations": r.get("citations"), "doi": r.get("doi"), "cite": r.get("cite"), "short": r.get("short"),
                       "claims": LS.claim_ids(r), "sections": LS.sec_ids(r), "role": r.get("role") if r.get("role") in ROLES else "background",
                       "quote": r.get("quote"), "map_finding": r.get("finding"), "full_text": bool(ft), "text": text, "bib": r.get("bib"),
                       "screen_model": r.get("screen_model")}
        P.append(papers[pid])
    by_tag = {p["tag"]: p for p in P}
    system = "You extract evidence from abstracts and full-text findings. Never add facts that are not in the text. Output only JSON." + LS.THINK_BRIEF
    head = (f"The papers below are about {SC.EVIDENCE_TOPIC}. For EACH paper return one "
            "object: {\"id\": <the bracketed id, verbatim>, \"finding\": <one sentence, only what the text states>, "
            "\"mechanism\": <the process the paper proposes or tests, or null>, "
            f"\"design\": <one of {DESIGNS}>, "
            "\"data\": <countries, survey or sample, years and N as stated, or null>, "
            f"\"measures\": <{SC.EVIDENCE_MEASURES}, as stated, or null>, "
            "\"effect\": <direction and size exactly as stated, or null>, "
            "\"limitation_or_gap\": <a limitation or open question the text itself states, or null>, "
            f"\"relevance\": 0-3 ({SC.EVIDENCE_REL})}}.\n\n")
    starts = list(range(0, len(P), BATCH))

    def tag_of(g):
        m = re.search(r"P\d{3}", str(g.get("id", "")))
        return m.group(0) if m else None

    def ask_papers(group, max_tokens=48000):
        body = "\n\n".join(f"[{p['tag']}] {p['title']} ({p['year']}, {p['venue']})\n{p['text']}" for p in group)
        ans, model, _cut = LS.ask(system, head + body + "\n\nReturn a JSON list.", "evidence", max_tokens)
        got = [g for g in (LS.parse_json_list(ans) or []) if tag_of(g) in {p["tag"] for p in group}]
        for g in got:
            g["_model"] = model
        return got

    def run_batch(i):
        """One batch; papers a cut-off answer left out are asked again in halves, down to one paper."""
        got, todo = [], [P[i:i + BATCH]]
        while todo and not LS._ABORT[0]:
            group = todo.pop(0)
            answer = ask_papers(group)
            got += answer
            seen = {tag_of(g) for g in answer}
            missing = [p for p in group if p["tag"] not in seen]
            if missing and len(group) > 1:
                half = max(1, (len(missing) + 1) // 2)
                todo += [missing[:half], missing[half:]] if len(missing) > 1 else [missing]
            elif missing:                                 # one paper alone, still nothing: a larger answer limit, once
                again = ask_papers(group, max_tokens=60000)
                got += again
                if not again:
                    print(f"[evidence] no answer for paper {group[0]['tag']} {group[0]['title'][:70]}", flush=True)
        print(f"[evidence] batch {i // BATCH + 1}/{len(starts)}: {len(got)} objects", flush=True)
        return got

    with ThreadPoolExecutor(max_workers=max(1, WORKERS)) as ex:
        answers = list(ex.map(run_batch, starts))      # processed in order below, so refs stay deterministic
    out, failed, used, bibs, years_cut = [], [], Counter(), [], 0
    for i, got in zip(starts, answers):
        best = {}
        for g in got:
            best.setdefault(tag_of(g), g)
        for p in P[i:i + BATCH]:
            g = best.get(p["tag"])
            if g is None:
                failed.append(p["tag"])
                continue
            try:
                rel = int(g.get("relevance", 0))
            except (TypeError, ValueError):
                rel = 0
            ref = f"E{len(out) + 1}"
            used[g.get("_model")] += 1
            data, cut_year = stated_years_only(clean(g.get("data")), p["title"] + " " + p["text"])
            years_cut += cut_year
            out.append({"id": p["id"], "ref": ref, "title": p["title"], "year": p["year"], "venue": p["venue"],
                        "citations": p["citations"], "doi": p["doi"], "cite": p["cite"], "short": p["short"],
                        "finding": clean(g.get("finding")) or p["map_finding"], "mechanism": clean(g.get("mechanism")),
                        "design": g.get("design") if g.get("design") in DESIGNS else "other", "data": data,
                        "measures": clean(g.get("measures")), "effect": clean(g.get("effect")),
                        "limitation_or_gap": clean(g.get("limitation_or_gap")),
                        "relevance": max(0, min(3, rel)), "claims": p["claims"], "sections": p["sections"], "role": p["role"],
                        "quote": p["quote"], "full_text": p["full_text"],
                        "screen_model": p.get("screen_model"), "evidence_model": g.get("_model")})
            if p.get("bib"):
                bibs.append(p["bib"].replace("{KEY,", "{" + ref + ",", 1))
    if failed or LS._ABORT[0]:
        print(f"EVIDENCE_INCOMPLETE {len(failed)} papers without an answer ({failed[:20]}); {OUT.name} NOT written. "
              "Rerun: answered batches are cached.", flush=True)
        sys.exit(3)
    models = json.loads((HERE / "out" / "models.json").read_text()) if (HERE / "out" / "models.json").exists() else {}
    models["evidence"] = LS.model_counts(used)
    doc = {"domain": SC.DOMAIN, "built": time.strftime("%F %T"), "source_table": Path(tab).name, "model": used.most_common(1)[0][0] if used else None, "models": models,
           "claims": SC.CLAIMS, "claim_titles": SC.CLAIM_TITLES, "sections": SC.SECTIONS, "designs": DESIGNS, "evidence": out}
    assert set(SC.CLAIM_TITLES) == set(SC.CLAIMS), "claim_titles must have one short title per claim id"
    bad_c = sorted({c for r in out for c in r["claims"] if c not in SC.CLAIMS})
    bad_s = sorted({s for r in out for s in r["sections"] if s not in SC.SECTIONS})
    assert not bad_c and not bad_s, f"rows carry claim ids or sections the map does not define: {bad_c} {bad_s}"
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    BIB.write_text("\n\n".join(bibs) + "\n")
    print(f"EVIDENCE_DONE {len(out)} rows of {len(P)} papers; relevance>=2: {sum(1 for r in out if r['relevance'] >= 2)}; "
          f"bib entries {len(bibs)}; a year not stated in the paper's text removed from the data field of {years_cut} rows; models {models}", flush=True)


if __name__ == "__main__":
    main()
