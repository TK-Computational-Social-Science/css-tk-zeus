#!/usr/bin/env python3
"""The page that lists a map's neighbouring topics: <map>/around/README.md, written from the files of around.py. No model.

    python3 around_index.py <map>

One line per topic: how many papers were found, how many test an effect, how many effects were coded, and what the topic
does to the map's own concept. That last count is taken over the effect rows the coder marked "the concept itself",
whichever outcome group around.py sorted them into, with the rule of around.py: a row counts when its cause is the topic or
its opposite, a result is reported and the paper is not a review; a study with two different results counts as mixed.
The coder's mark is loose (18 Dec 2026: 31 of 55 such rows held when read), so <map>/around/own_concept_read.csv, when it
is there, decides: a row whose reading starts with "holds" counts, with its direction turned round where the reading says
so; any other reading takes the row out; a row with no reading counts as coded and is reported as not read.
Everything under a "## Notes" heading of an existing page is kept as it is: that is where a person writes what a reading
of the rows showed. read_map.py prints the short table of this page on the map's front page.
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

OWN = "the concept itself"
TURN = {"increases": "decreases", "decreases": "increases"}
yes = lambda v: str(v).strip().lower() == "true"      # noqa: E731


def own_rows(effects):
    """the rows that the coder marked as an effect on the map's own concept and that around.py counts"""
    return [e for e in effects if e.get("near") == OWN and yes(e.get("counted")) and e.get("kind_result") != "not reported" and e.get("evidence") != "review of other studies"]


def readings(map_folder):
    """{(topic, key, cause, outcome): reading} of <map>/around/own_concept_read.csv; empty when nobody has read the rows"""
    f = Path(map_folder) / "around" / "own_concept_read.csv"
    if not f.is_file():
        return {}
    with f.open(encoding="utf-8", newline="") as h:
        return {(r["topic"], r["key"], r["cause_as_studied"], r["outcome_as_measured"]): r["reading"] for r in csv.DictReader(h)}


def own_counts(effects, causal_only=False, read=None, topic=""):
    """({result: studies}, rows not read) over the rows on the map's own concept that hold; without readings, all rows as coded"""
    per, unread = defaultdict(set), 0
    for e in own_rows(effects):
        how = (read or {}).get((topic, e["key"], e["cause_as_studied"], e["outcome_as_measured"]))
        unread += how is None and bool(read)
        if (how is None or how.startswith("holds")) and (yes(e.get("causal")) or not causal_only):
            turned = how is not None and "turned round" in how and e["kind_result"] in TURN
            per[e["key"]].add(TURN[e["kind_result"]] if turned else e["kind_result"])
    return Counter(next(iter(v)) if len(v) == 1 else "mixed/conditional" for v in per.values()), unread


def arrows(c):
    n = sum(c.values())
    return f"{n}: {c['increases']} ↑ · {c['decreases']} ↓ · {c['null']} null · {c['mixed/conditional']} mixed" if n else "none"


def topic_line(folder, read=None):
    """the facts of one topic folder, or None when around.py has not finished there"""
    need = [folder / n for n in ("topic.json", "effects.csv", "outcomes.csv", "report.md")]
    if not all(p.is_file() for p in need):
        return None
    t = json.loads(need[0].read_text(encoding="utf-8"))
    with need[1].open(encoding="utf-8", newline="") as f:
        effects = list(csv.DictReader(f))
    with need[2].open(encoding="utf-8", newline="") as f:
        outcomes = list(csv.DictReader(f))
    head = need[3].read_text(encoding="utf-8")[:1500]
    found, testing, made = (re.search(p, head) for p in (r"([\d,]+) papers found", r"([\d,]+) test effects", r"_Made (\d{4}-\d{2}-\d{2})"))
    return {"name": folder.name, "topic": t.get("topic") or folder.name, "definition": " ".join(str(t.get("definition") or "").split()),
            "model": str(t.get("model") or "").split("/")[-1], "made": made.group(1) if made else "",
            "found": found.group(1) if found else "", "testing": testing.group(1) if testing else "",
            "effects": len(effects), "causal": sum(yes(e.get("causal")) for e in effects),
            "in_map": len({e["key"] for e in effects if e.get("ref_in_map")}), "outcomes": sum(o["outcome"] != "ungrouped" for o in outcomes),
            "marked": len(own_rows(effects)), "own": own_counts(effects, False, read, folder.name)[0], "own_causal": own_counts(effects, True, read, folder.name)[0],
            "unread": own_counts(effects, False, read, folder.name)[1], "was_read": bool(read)}


def topics(map_folder):
    around = Path(map_folder) / "around"
    read = readings(map_folder)
    return [x for x in (topic_line(f, read) for f in sorted(around.iterdir()) if f.is_dir()) if x] if around.is_dir() else []


def table(map_folder, link="around/"):
    """the short table: one row per topic, with what it does to the map's own concept"""
    rows = topics(map_folder); held = "that hold when read" if any(x["was_read"] for x in rows) else "as coded, not read"
    out = [f"| Topic | Papers found | Test an effect | Effects coded | Rows coded as on the map's own concept | Studies {held} | Of them causal |", "|---|---|---|---|---|---|---|"]
    return out + [f"| [{x['topic']}]({link}{x['name']}/report.md) | {x['found']} | {x['testing']} | {x['effects']:,} | {x['marked']}{' (' + str(x['unread']) + ' not read)' if x['unread'] else ''} | "
                  f"{arrows(x['own'])} | {arrows(x['own_causal'])} |" for x in rows]


def page(map_folder):
    lines = topics(map_folder)
    out = ["# Neighbouring topics", "",
           "Each topic here is a cause that the literature on the map's concept keeps naming. For each one `tools/map_build/around.py` "
           "searched Semantic Scholar and OpenAlex, coded from the abstract every effect a study tests, on any outcome, and sorted the "
           "outcomes. So a topic shows what a cause does beyond the map's own concept, and a fall in turnout is never counted as a fall "
           "in hostility. The codings are a language model's reading of abstracts; the Notes at the end say what a reading by hand found.", "",
           "↑ = more of the topic goes with more of the map's concept. The two last columns count studies, not effects, over the rows "
           "the coder marked as the concept itself and that held when the row was read (`own_concept_read.csv`, one line per row with the "
           "reading). Each topic's own page sorts all its outcomes and gives verdicts; those are as coded and have not been read.", ""]
    out += table(map_folder, "")
    out += ["", "## What counts as each topic", ""]
    out += [f"- **{x['topic']}** ({x['outcomes']} outcome groups; {x['in_map']} of its studies were in the map already; made {x['made']}, "
            f"coded by {x['model']}): {x['definition']}" for x in lines]
    out += ["", "## Files of a topic", "",
            "`report.md` is the page to read. `effects.csv` has one row per study and effect, `outcomes.csv` the counts and verdicts per "
            "outcome group, `topic.json` the definition and the search terms, `coded.json` and `outcomes.json` what the model returned. "
            "Abstracts are publishers' texts and are not kept here. A new topic: `python3 tools/map_build/around.py <map> \"<topic>\"`, "
            "then `python3 tools/map_build/around_index.py <map>` and a rebuild of the search index.", ""]
    old = Path(map_folder) / "around" / "README.md"
    if old.is_file() and "\n## Notes" in old.read_text(encoding="utf-8"):
        out.append("## Notes" + old.read_text(encoding="utf-8").split("\n## Notes", 1)[1].rstrip() + "\n")
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    p = Path(sys.argv[1]) / "around" / "README.md"
    p.write_text(page(sys.argv[1]), encoding="utf-8")
    print("wrote", p)
