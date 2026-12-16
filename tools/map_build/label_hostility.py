#!/usr/bin/env python3
"""What happened to hostility itself in each study of a map? Adds the field `hostility` to evidence.json.

    python3 label_hostility.py <map> [refs.json]        # refs.json: {"E6": "less", ...}, labels read again afterwards; they go before the two passes

The label `direction` says whether the MEASURE rose or fell. Some measures are good things (warmth, willingness to talk), so "increases outcome"
can mean less hostility: in the first map eight treatments that worked were counted as having backfired. Here the text model goes over all
studies twice, in different order; where its two answers differ the label is "unsure". Values: less, more, none, mixed, other, unsure.
"""
import concurrent.futures as cf, json, random, sys
from collections import Counter
from pathlib import Path

import derive_structure as DS
import lit_search as LS

LABELS = ("less", "more", "none", "mixed", "other")
SYS = "You code research findings. Judge only from the text given. Output only a JSON list." + LS.THINK_BRIEF
ASK = """For each study: what happened to relations between opposing political camps (or groups) because of, or together with, the thing studied?

"less"  = less hostility: dislike, distrust, anger, bias, avoidance or discrimination towards the other side went DOWN, or warmth, sympathy, trust, or willingness to talk or work with them went UP
"more"  = more hostility: dislike, distrust, anger, bias, avoidance or discrimination towards the other side went UP (or was higher), or warmth, trust or willingness went DOWN
"none"  = it was measured and did not change, or there was no relation
"mixed" = less in some groups, measures or conditions and more or nothing in others, with no overall answer
"other" = the finding is not about how the camps feel or behave towards each other (for example: what hostility does to health, voting or democracy; how to measure it; opinions on issues; support for violence or undemocratic acts)

Careful: a measure that "increases" can be a good thing. Read what was measured.
When hostility itself is the CAUSE in the study and the outcome is something else, the answer is "other".
Return one object per study: {"ref": "E1", "hostility": "less"|"more"|"none"|"mixed"|"other"}

STUDIES
"""


def once(rows, seed):
    rows = rows[:]; random.Random(seed).shuffle(rows)

    def some(b):
        got, _ = DS.ask_list(SYS, ASK + "\n".join(f"[{e['ref']}] {e['title']}. Studied: {e['mechanism']}. Measured: {e['measures']}. Found: {e['finding']} \"{e['quote']}\"" for e in b), "hostility", 8000)
        return {o["ref"]: o["hostility"] for o in got if o.get("ref") in {e["ref"] for e in b} and o.get("hostility") in LABELS}
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        return {k: v for d in ex.map(some, [rows[i:i + 12] for i in range(0, len(rows), 12)]) for k, v in d.items()}


def main():
    f = Path(sys.argv[1]) / "evidence.json"; doc = json.loads(f.read_text(encoding="utf-8")); rows = doc["evidence"]
    again = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if len(sys.argv) > 2 else {}
    a, b = once(rows, 1), once(rows, 2)
    for e in rows:
        x, y = a.get(e["ref"]), b.get(e["ref"])
        e["hostility"] = again.get(e["ref"]) or (x if x and x == y else "unsure")
    f.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("HOSTILITY", dict(Counter(e["hostility"] for e in rows)), "| the two passes agree on", sum(a.get(e["ref"]) == b.get(e["ref"]) for e in rows), "of", len(rows))


if __name__ == "__main__":
    main()
