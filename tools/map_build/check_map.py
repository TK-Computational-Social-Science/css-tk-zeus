#!/usr/bin/env python3
"""Checks of a finished literature memory map (run in the map folder): schema, claim and section tags, counts, quotes
re-verified against the abstracts, models named in the logs, and N random rows printed next to their abstracts for reading.

Usage: python3 check_map.py [n_random_rows] [seed]
"""
import glob, json, random, re, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scope as SC
import lit_search as LS

FIELDS = ["id", "ref", "title", "year", "venue", "citations", "doi", "cite", "short", "finding", "mechanism", "design", "data", "measures",
          "effect", "limitation_or_gap", "relevance", "claims", "sections", "role", "quote", "full_text", "screen_model", "evidence_model"]
n_show = int(sys.argv[1]) if len(sys.argv) > 1 else 10
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 20261215
doc = json.loads((HERE / "memory_map" / "evidence.json").read_text())
rows = doc["evidence"]
tab = json.load(open(sorted(glob.glob(str(HERE / "out" / f"LIT_SEARCH_{SC.NAME}_*_table.json")))[-1]))
by_id = {}
for r in tab:
    doi = (r.get("doi") or "").lower()
    by_id[r.get("s2") or ("doi:" + doi if doi else "title:" + LS.tkey(r))] = r
ok = True


def check(cond, msg):
    global ok
    print(("ok   " if cond else "FAIL ") + msg)
    ok = ok and bool(cond)


print(f"MAP {SC.NAME}: domain {doc['domain']!r}, built {doc['built']}")
print("models:", json.dumps(doc.get("models"), ensure_ascii=False))
check(all(list(r) == FIELDS for r in rows), f"all {len(rows)} rows have the 22 fields of the existing map in the same order, then screen_model and evidence_model")
check(all(r["screen_model"] in (LS.TEXT_MODEL, LS.FALLBACK_MODEL) and r["evidence_model"] in (LS.TEXT_MODEL, LS.FALLBACK_MODEL) for r in rows),
      f"every row names the model that screened it and the model that wrote its evidence: screen {dict(Counter(r['screen_model'] for r in rows))}, evidence {dict(Counter(r['evidence_model'] for r in rows))}")
check([r["ref"] for r in rows] == [f"E{i + 1}" for i in range(len(rows))], "refs run E1..En without a gap")
bad_c = sorted({c for r in rows for c in r["claims"] if c not in doc["claims"]})
bad_s = sorted({s for r in rows for s in r["sections"] if s not in doc["sections"]})
check(set(doc.get("claim_titles") or {}) == set(doc["claims"]) and all(1 <= len(t.split()) <= 6 for t in doc["claim_titles"].values()),
      "claim_titles: one short title per claim id")
check(not bad_c, f"every claim id in the rows is a key of the header's claims {bad_c or ''}")
check(not bad_s, f"every section in the rows is in the header's sections {bad_s or ''}")
check(all(r["role"] in ("support", "threat", "contradict", "background") for r in rows), "roles are support / threat / contradict / background")
check(all(r["design"] in doc["designs"] for r in rows), "designs come from the header's list")
check(all((r["finding"] or "").strip() and (r["title"] or "").strip() for r in rows), "every row has a finding and a title")
check(set(doc) >= {"domain", "built", "claims", "claim_titles", "designs", "models", "sections", "evidence"}, "the header has domain, built, claims, claim_titles, sections, designs, models")
check(all(r["cite"] and r["short"] for r in rows), "every row has a verified citation")
check(len({r["id"] for r in rows}) == len(rows), "paper ids are unique")
dois = [r["doi"].lower() for r in rows if r.get("doi")]
check(len(set(dois)) == len(dois), f"DOIs are unique ({len(dois)} rows with a DOI)")
nq = sum(1 for r in rows if r.get("quote"))
bad_q = [r["ref"] for r in rows if r.get("quote") and r["id"] in by_id and
         not LS.quote_in(r["quote"], by_id[r["id"]]["title"] + " " + (by_id[r["id"]].get("abstract") or ""))]
check(not bad_q, f"quotes found again in title+abstract: {nq - len(bad_q)}/{nq} (rows without a verified quote: {len(rows) - nq}) {bad_q[:8] or ''}")
bib = (HERE / "memory_map" / "references.bib").read_text()
keys = re.findall(r"^@\w+\{(E\d+),", bib, re.M)
check(set(keys) <= {r["ref"] for r in rows} and len(keys) == len(set(keys)), f"references.bib: {len(keys)} entries, each keyed by a row ref ({len(rows) - len(keys)} rows without one)")
mods = " ".join(str(v) for v in (doc.get("models") or {}).values())
text_models = " ".join(str(v) for k, v in (doc.get("models") or {}).items() if k != "ranking")
check(not re.search(r"codex|gpt-|qwen|gemma|mistral|deepseek", text_models, re.I), "no other model than the two text models in the reading and writing steps")
check(set(doc.get("models") or {}) >= {"ranking", "screen", "fulltext", "brief", "evidence"}, "the header names the model of every step")
allowed = {LS.TEXT_MODEL, LS.FALLBACK_MODEL}
cached = Counter(json.loads(Path(p).read_text()).get("model") for p in glob.glob(str(HERE / "cache" / "text_*.json")))
check(set(cached) <= allowed and cached, f"every cached answer of the text steps names GLM-5.3 or the MiniMax-M3.1 fallback: {dict(cached)}")
used = Counter([r.get("screen_model") for r in tab if r.get("screen_model")] + [r.get("ft_model") for r in tab if r.get("ft_model")])
check(set(used) <= allowed, f"screening and full-text answers in the table come from those models only: {dict(used)}")
check(not [p for p in glob.glob(str(HERE / "cache" / "llm_*"))] and not [p for p in glob.glob(str(HERE / "cache" / "*codex*"))], "no cache file of an earlier pipeline in this folder")
unscreened = [r["title"][:60] for r in tab if r.get("rel") is None]
check(not unscreened, f"every ranked paper has a screening answer ({len(tab) - len(unscreened)}/{len(tab)}) {unscreened[:3] or ''}")
brief_model = str((doc.get("models") or {}).get("brief"))
check(brief_model.split(" ")[0] in allowed, f"the brief was written in full by {brief_model}")
last = "\n".join(Path(p).read_text(errors="replace") for p in [HERE / "lit_search_run.out", HERE / "map_evidence_run.out"] if Path(p).exists())
check("EVIDENCE_DONE" in last and "EVIDENCE_INCOMPLETE" not in last, "the evidence step answered for every paper (EVIDENCE_DONE in its last run)")
check(not re.search(r"Traceback|ABORT|=== stopped", last), "no crash, abort or stop in the last run of the chain")
allog = (HERE / "lit_search.log").read_text(errors="replace") if (HERE / "lit_search.log").exists() else ""
print("whole log (all runs of this folder): text call failed", len(re.findall(r"text call failed", allog)), "| fallback answered", len(re.findall(r"fallback answered", allog)),
      "| empty at the token limit", len(re.findall(r"empty answer at the token limit", allog)), "| screen: no answer for", len(re.findall(r"screen: no answer for", allog)),
      "| seeds not matched", sorted(set(re.findall(r"seed not matched in S2: (.*?) ->", allog))))
print("last run:", " ".join(re.findall(r"=== done in .*", last))[:600])
scr = Counter(r.get("screen_model") for r in tab if r.get("screen_model"))
print("table:", len(tab), "ranked;", sum(1 for r in tab if r.get("rel") is not None), "screened;", sum(1 for r in tab if (r.get("rel") or 0) >= 2), "relevant 2-3;",
      sum(1 for r in tab if r.get("verified")), "verified;", sum(1 for r in tab if r.get("quote_ok")), "quotes verified at screening;",
      sum(1 for r in tab if r.get("fulltext") == "ok"), "read in full; screen models", dict(scr))
print("rows:", len(rows), "| relevance", dict(sorted(Counter(r["relevance"] for r in rows).items())), "| full text read", sum(1 for r in rows if r["full_text"]))
print("roles:", dict(Counter(r["role"] for r in rows).most_common()))
print("designs:", dict(Counter(r["design"] for r in rows).most_common()))
print("claims:", {c: sum(1 for r in rows if c in r["claims"]) for c in doc["claims"]}, "| no claim:", sum(1 for r in rows if not r["claims"]))
print("sections:", {s: sum(1 for r in rows if s in r["sections"]) for s in doc["sections"]}, "| no section:", sum(1 for r in rows if not r["sections"]))
print("years:", dict(sorted(Counter((r["year"] or 0) // 5 * 5 for r in rows).items())))
print("fields filled: " + ", ".join(f"{k} {sum(1 for r in rows if r.get(k))}" for k in ("mechanism", "data", "measures", "effect", "limitation_or_gap")))
random.seed(seed)
for r in random.sample(rows, min(n_show, len(rows))):
    t = by_id.get(r["id"], {})
    print("\n" + "=" * 110)
    print(f"[{r['ref']}] {r['short']} | {r['title'][:110]} | {r['venue']} | rel {r['relevance']} | {r['role']} {r['claims']} {r['sections']} | {r['design']}")
    for k in ("finding", "mechanism", "data", "measures", "effect", "limitation_or_gap", "quote"):
        print(f"  {k.upper()}: {r.get(k)}")
    print("  ABSTRACT: " + (t.get("abstract") or "(none)")[:1500])
    if r["full_text"]:
        print("  FULL-TEXT FINDINGS: " + " | ".join(f.get("finding") or "" for f in (t.get("ft_findings") or [])[:6])[:900])
print("\nCHECK_" + ("OK" if ok else "FAILED"))
