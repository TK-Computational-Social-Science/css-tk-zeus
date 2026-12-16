#!/usr/bin/env python3
"""Does the stored finding of each study say what its abstract says? Corrects evidence.json where a model turned a result round.

    python3 check_findings.py <map> [passes]        # passes: how often all findings are gone through, in different order (2)

The quote of a study is copied from its abstract and checked by script, but the finding beside it is the model's own sentence. In the first map one
said "less likely" although the abstract says "more likely" (beside an odds ratio below 1, which the model had taken as the truth). Set MAP_TEXT_MODEL
to another model than the one that read the abstracts: the reader stands by its own mistakes (Gemma, asked twice about its own sentence, chose the
wrong one both times). The model compares all findings with their abstracts. A finding that it calls wrong is put beside the corrected one, unnamed
and in both orders; it is corrected only when the new one is chosen both times, or once with a "both", and a script finds the new quote and every
number in the abstract. The old sentence stays in the record as `said_before`; every case it named is written to checked_findings.json.
"""
import concurrent.futures as cf, json, random, sys
from pathlib import Path

import label_hostility as LH
import lit_search as LS
import map_records as MR
import wiki as W

SYS = "You check the records of a literature map against the abstracts they come from. Use ONLY the text given. Output only a JSON list." + LS.THINK_BRIEF
WAYS = ("reduces outcome", "increases outcome", "null", "mixed/conditional")
ASK = """For each study compare the stored FINDING with the ABSTRACT, word by word. Do the two say DIFFERENT things on one of these points?
- which way it goes: raises or lowers, more or less likely, stronger or weaker, warmer or colder
- whether there was an effect or a relation at all
- which group or condition it was, and what was compared with what
- a cause, where the abstract speaks only of a relation
Not a fault: leaving something out, other words for the same, a shorter sentence. When an abstract does not fit together (for example "more likely" beside an odds ratio below 1), the finding has to say what its WORDS say.
Return only the studies whose finding is wrong on such a point, an empty list when all are right:
{"ref": "E1", "wrong": "<what is wrong, 3 to 15 words>", "quote": "<EXACT copy of the 6 to 40 consecutive words of the abstract that show it>", "right": "<the finding, corrected, one sentence>", "direction": "reduces outcome" | "increases outcome" | "null" | "mixed/conditional"}
direction: what happened to the thing that was measured.

STUDIES
"""
CHOOSE = """For each study: which of the two sentences says what the abstract says? "A", "B", "both" when the difference between them does not matter, or "neither".
Return a list with one object per study: {"ref": "E1", "says": "A" | "B" | "both" | "neither"}

STUDIES
"""


def ask(head, rows, tag, text, size=6):
    """The question about all rows, a few at a time: {ref: answer}."""
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        got = ex.map(lambda b: W.ask_list(SYS, head + "\n\n".join(map(text, b)), tag, 24000), [rows[i:i + size] for i in range(0, len(rows), size)])
        return {o["ref"]: o for g in got for o in g if isinstance(o, dict) and o.get("ref") in {e["ref"] for e in rows}}


def main():
    f = Path(sys.argv[1]) / "evidence.json"; doc = json.loads(f.read_text(encoding="utf-8")); passes = int((sys.argv[2:] or ["2"])[0]); sys.argv = sys.argv[:1]
    text = {}
    for r in MR.corpus():
        text.update({k: r["abstract"] for k in ((r.get("doi") or "").lower(), LS.norm(r["title"])) if k})
    rows = [dict(e, abstract=text.get((e.get("doi") or "").lower()) or text.get(LS.norm(e["title"])) or "") for e in doc["evidence"] if e.get("read") == "abstract"]
    rows = [e for e in rows if e["abstract"]]; by = {e["ref"]: e for e in rows}
    show = lambda e: f"[{e['ref']}] {e['title']}\nFINDING: {e['finding']}\nMEASURED: {e['measures']}\nABSTRACT: {e['abstract'][:2600]}"      # noqa: E731
    seen = [ask(ASK, random.Random(s).sample(rows, len(rows)), "check_finding", show) for s in range(1, passes + 1)]
    named = {k: v for s in seen for k, v in s.items()}
    for k, o in list(named.items()):
        whole = by[k]["title"] + " " + by[k]["abstract"]; new = " ".join(str(o.get("right") or "").split())
        if not new or LS.norm(new) == LS.norm(by[k]["finding"]) or not MR.quoted(str(o.get("quote")), by[k]["abstract"]) or any(not MR.printed(n, whole) for n in MR.numbers(new)) or o.get("direction") not in WAYS:
            del named[k]
    pair = lambda e, turn: f"[{e['ref']}] {e['title']}\n" + "\n".join(f"{n}: {s}" for n, s in zip("AB", (e["finding"], named[e["ref"]]["right"])[::-1 if turn else 1])) + f"\nABSTRACT: {e['abstract'][:2600]}"      # noqa: E731
    doubt = [by[k] for k in named]
    first, second = ask(CHOOSE, doubt, "check_choice", lambda e: pair(e, False), 4), ask(CHOOSE, doubt[::-1], "check_choice", lambda e: pair(e, True), 4)
    said = {k: (first.get(k, {}).get("says"), second.get(k, {}).get("says")) for k in named}
    sure = [k for k in named if said[k] in (("B", "A"), ("B", "both"), ("both", "A"))]
    for e in doc["evidence"]:
        if e["ref"] in sure:
            o = named[e["ref"]]
            e.update(said_before=e["finding"], finding=" ".join(o["right"].split()), quote=o["quote"], direction=o["direction"])
            print(f"{e['ref']} {e['short']}: {o['wrong']}\n   was  {e['said_before']}\n   now  {e['finding']} ({e['direction']})\n   quote {e['quote']}", flush=True)
    labels = [LH.once([e for e in doc["evidence"] if e["ref"] in sure], s) for s in (1, 2)]
    for e in doc["evidence"]:
        if e["ref"] in sure:
            a, b = (x.get(e["ref"]) for x in labels); old = e.get("hostility"); e["hostility"] = a if a and a == b else "unsure"
            if old != e["hostility"]:
                print(f"   {e['ref']} hostility: {old} -> {e['hostility']}")
    f.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    left = [k for k in named if k not in sure]
    print("LEFT AS THEY ARE:", "; ".join(f"{k} ({named[k]['wrong']}; {'/'.join(map(str, said[k]))})" for k in left))
    (f.parent / "checked_findings.json").write_text(json.dumps([{"ref": k, "before": by[k]["finding"], **named[k], "chosen": said[k], "corrected": k in sure, "abstract": by[k]["abstract"]} for k in named], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"CHECKED {len(rows)} findings; named in {' and '.join(str(len(s)) for s in seen)}, {len(named)} with a proof; {len(sure)} corrected")


if __name__ == "__main__":
    main()
