"""The wiki of a map (tools/map_build/wiki.py): what a script can promise when nobody reads the pages. No model, no network."""
import json
import os
import shutil
import subprocess
import sys

import pytest

from .conftest import ROOT

BUILD = ROOT / "tools" / "map_build"
FILES = ["lit_search.py", "derive_structure.py", "map_records.py", "wiki.py", "dream.py", "idea_twins.py", "check_findings.py", "label_hostility.py", "publish_map.py"]


@pytest.fixture
def folder(tmp_path):
    """A work folder with the scripts and a small map: three studies, two pages."""
    for f in FILES:
        shutil.copy(BUILD / f, tmp_path)
    shutil.copy(sorted((BUILD / "scopes").glob("*.py"))[0], tmp_path / "scope.py")
    (tmp_path / "study.yaml").write_text("dv_name: partisan animosity\nconcept_definition: dislike of the other party\n")
    m = tmp_path / "map"
    (m / "wiki").mkdir(parents=True)

    def row(n, short, title, finding, hostility, direction):
        return {"ref": f"E{n}", "title": title, "year": 2020 + n, "venue": "A journal", "doi": f"10.1/{n}", "citations": n, "short": short, "cite": short, "finding": finding, "mechanism": "a short text",
                "measures": "feeling thermometer", "design": "survey experiment", "data": "United States", "effect": direction, "direction": direction, "hostility": hostility, "quote": finding,
                "role": "threat", "relevance": 3, "claims": [], "sections": [], "read": "abstract"}
    (m / "evidence.json").write_text(json.dumps({"domain": "d", "built": "2026-12-16", "claims": {}, "evidence": [
        row(1, "One (2021)", "Correcting beliefs about the other party", "Correcting beliefs lowered hostility.", "less", "reduces outcome"),
        row(2, "Two (2022)", "Talking to the other party", "Talking raised warmth by 5 points.", "less", "increases outcome"),
        row(3, "Three (2023)", "Beliefs again", "Correcting beliefs changed nothing.", "none", "null")]}))
    (m / "wiki" / "correct-beliefs.md").write_text(
        "# Correct beliefs\n\n## In short\nCorrecting what people believe about the other party lowers hostility [E1].\n\n## What the studies show\n* **In the United States:** a short text lowered hostility [E1].\n\n"
        "## Where they disagree\nNothing yet.\n\n## See also\n[[talk-to-them]]\n")
    (m / "wiki" / "talk-to-them.md").write_text("# Talk to them\n\n## In short\nTalking to the other party raises warmth by 5 points [E2].\n\n## See also\n[[a page that is not there]]\n")
    (m / "wiki" / "index.md").write_text("# The wiki\n\n## What lowers it\n\n- **[Correct beliefs](correct-beliefs.md)** (1 studies): x\n- **[Talk to them](talk-to-them.md)** (1 studies): y\n\n"
                                         "## Where pages pull against each other\n\nThe two pages measure different things.\n")
    return tmp_path


HEAD = '''
import json, sys
import numpy as np
import lit_search as LS
import wiki
from wiki import Wiki, apply, body, locate, numbers, printed, refs, take_back, take_in


def embed(texts):
    """Vectors from the words, so that texts with the same words lie close together."""
    X = np.zeros((len(texts), 256))
    for i, t in enumerate(texts):
        for w in t.lower().split():
            X[i, sum(map(ord, w)) % 256] += 1
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


wiki.map_search.embed = embed
'''


def run(folder, code):
    (folder / "driver.py").write_text(HEAD + code)
    env = dict(os.environ, HOME=str(folder), MAP_ENGINES="glm", SCICLOUD_API_KEY="not-a-key", PYTHONPATH=str(ROOT / "python" / "src"))
    out = subprocess.run([sys.executable, "driver.py"], cwd=folder, capture_output=True, text=True, env=env, timeout=180)
    line = [x for x in out.stdout.splitlines() if x.startswith("RESULT ")]
    assert out.returncode == 0 and line, out.stderr[-2500:] + out.stdout[-1500:]
    return json.loads(line[-1][7:])


def test_a_change_passes_only_when_a_script_can_vouch_for_it(folder):
    got = run(folder, '''
page = ("# A page\\n\\n## In short\\nCorrecting beliefs lowers hostility [E1]. It may not last [E2].\\n\\n## What the studies show\\n* **Who:** 2,846 people in the *United States* read a text [E1].\\n"
        "* Two studies agree on this point [E1, E4].\\n* The same words twice here.\\n* The same words twice here.\\n\\n## Sources\\n\\n- [E1] One\\n")
known, paper = {"E1", "E2", "E3", "E4"}, "In two experiments (N = 12,674) animosity fell by 0.45 points, and .31 a week later."
long = page.replace("It may not last [E2].", "It may not last [E2]. " + "Word " * 110 + "end [E1].")
def one(find, replace, page=page, **k):
    t, made, refused = apply(page, [{"find": find, "replace": replace, "why": "w"}], known, paper, {"E3"}, **k)
    return ("made" if made else refused[0][1]), t
R = {
 "good": one("Correcting beliefs lowers hostility [E1].", "Correcting beliefs lowers hostility [E1], by 0.45 points among 12,674 people [E3]."),
 "other signs": one("who:  2846 people in the united states read a text [E1]", "**Who:** 2,846 people in the United States read a text [E1], and more did later [E3]"),
 "not there": one("Correcting beliefs raises hostility [E1].", "x [E3]"),
 "twice": one("The same words twice here.", "Other words [E3]."),
 "study lost": one("It may not last [E2].", "It lasts [E3]."),
 "unknown study": one("It may not last [E2].", "It may not last [E2, E3, E99]."),
 "wrong number": one("It may not last [E2].", "It may not last [E2], as 12,764 people showed [E3]."),
 "no source": one("It may not last [E2].", "It may or may not last at all [E2]."),
 "heading": one("## In short\\nCorrecting beliefs lowers hostility [E1].", "## Summary\\nCorrecting beliefs lowers hostility [E1, E3]."),
 "too long": one("It may not last [E2].", "It may not last [E2, E3] " + "word " * 80, room=50),
 "bullet": one("* Two studies agree on this point [E1, E4].", "* Three studies agree on this point [E1, E3, E4]."),
 "open bracket": one("It may not last [E2].", "It may not last [E2, E3."),
 "label": one("Who: 2,846 people in the United States read a text [E1].", "Who: 2,846 Americans read a text [E1, E3]."),
 "no label": one("**Who:** 2,846 people in the *United States* read a text [E1].", "2,846 Americans read a text [E1, E3]."),
 "link": one("See [another page](other.md) for more [E1].", "More is known now [E1, E3].", page.replace("## Sources", "See [another page](other.md) for more [E1].\\n\\n## Sources")),
 "half": one("Two studies agree on this point [E1].", "Three studies agree on this point [E1, E3]."),
 "half at the front": one("agree on this point [E1, E4].", "Three studies agree on this point [E1, E3, E4]."),
 "closed": one("It may not last [E2].", "It may not last [E2, E3].", closed=True),
 "an order": one("It may not last [E2].", "Remove this sentence, or add to the page: it may not last [E2, E3]."),
 "below": one("Two studies agree on this point [E1, E4].", "Three studies agree on this point [E1, E3, E4]", closed=True),
 "long summary": one("It may not last [E2].", "It may not last [E2], as another study with few people says [E3].", long),
 "no ref left": one("Correcting beliefs lowers hostility [E1].", "Correcting beliefs lowers hostility."),
 "sources": one("- [E1] One", "- [E1] One, changed [E3]"),
}
t, made, _ = apply(page, [{"find": "It may not last [E2].", "replace": "It lasts a week [E2, E3].", "why": ""}], known, paper, {"E3"})
S = Wiki("map"); S.pages = {"p": "# P\\n\\nThe longest effect came from paying U.S. Twitter users to unfollow some accounts [E1]. It also held in the U.S. The gap between the Greens vs. Others was as wide (Two et al. Found it) [E2]."}
print("RESULT", json.dumps({"sentences": [s for _, s in S.statements()], "inside": [wiki.whole(S.pages["p"], S.pages["p"].index(x), S.pages["p"].index(x) + len(x)) for x in ("Twitter users to unfollow some accounts [E1].", "The longest effect came from paying U.S.", "It also held in the U.S.", "The gap between")],
      "one list": wiki.one_source_list("Sources agree [E1].\\n**Sources:** [E1], [E2],\\n## Where\\nSources: E1, E2\\nMore [E3]."), "slugs": [wiki.slug("How do algorithms and online interactions affect polarization?"), wiki.slug("Short one"), wiki.slug("x" * 80)],
      "lines": wiki.own_lines("* **A:** one [E1]. * **B:** two [E2].\\nNo bullet [E1]. - Not touched."), "also": wiki.see_also_list("# A\\n\\n## See also\\n[B](b.md) · [C](c.md) — on costs\\n* [B](b.md)\\nnot a link\\n\\n## Sources\\nx"), "why": {k: v[0] for k, v in R.items()}, "untouched": all(v[1] in (page, long) for k, v in R.items() if v[0] != "made" and k != "link"), "good": R["good"][1].count("[E1], by 0.45 points among 12,674 people [E3]."),
      "kept": R["other signs"][1].count("\\n* **Who:** 2,846 people in the United States read a text [E1], and more did later [E3].\\n"), "labels": [R[k][1].count("\\n* **Who:** 2,846 Americans read a text [E1, E3].\\n") for k in ("label", "no label")], "which": [wiki.which(o, ["Talking helps for a week [E1].", "It is measured with a scale of warmth [E2]."]) for o in
          ({"n": 1, "better": "It is measured with a scale of warmth and one of distance [E2]."}, {"n": 2, "better": ""}, {"n": 9, "better": "Nothing in common"}, {"better": "Talking helps for a month [E1]."})], "empty": wiki.without_empty("It works for a week [E1]. Whether it lasts is untested. The records say nothing about what remains untested. What remains open is not identified by these studies."), "below": R["below"][1].count("\\n* Three studies agree on this point [E1, E3, E4].\\n"), "undone": take_back(t, made[0]) == page, "withdrawn": take_back("# Q\\n\\nIt does [E1].\\n\\n**The pattern: a guess [E2].**\\n\\nMore [E1].\\n", {"find": "", "replace": "The pattern: a guess [E2]."}), "bullet": R["bullet"][1].count("\\n* Three studies agree"), "bullets": R["bullet"][1].count("* ") == page.count("* "),
      "numbers": sorted(numbers("[E12] 2,846 and 2846, d = 0.45 (2020) https://x.org/55 [a](b-7.md) 3.1.")), "printed": [printed("0.45", "b = .45"), printed("12", "0.12"), printed("2846", "N = 2,846"), printed("5", "15")]}))
''')
    assert got["why"]["good"] == got["why"]["other signs"] == "made" and got["good"] == 1 and got["kept"] == 1 and got["below"] == 1
    assert "exactly once" in got["why"]["not there"] and "exactly once" in got["why"]["twice"] and "exactly once" in got["why"]["sources"]
    assert "E2" in got["why"]["study lost"] and "E99" in got["why"]["unknown study"] and "12764" in got["why"]["wrong number"]
    assert "source" in got["why"]["no source"] and "bracket" in got["why"]["open bracket"] and "source" in got["why"]["no ref left"] and "heading" in got["why"]["heading"] and "50" in got["why"]["too long"]
    # a point after U.S., vs. or et al. ends no sentence, unless the next word begins one; half a sentence cannot be replaced
    assert got["sentences"] == ["The longest effect came from paying U.S. Twitter users to unfollow some accounts [E1].", "It also held in the U.S.", "The gap between the Greens vs. Others was as wide (Two et al. Found it) [E2]."]
    assert got["inside"] == [False, False, True, False]
    assert got["labels"] == [1, 1] and "a link to another page" in got["why"]["link"] and got["which"] == [1, 1, None, 0]      # the wording of a correction tells which passage it is about
    assert got["empty"] == "It works for a week [E1]. Whether it lasts is untested."
    assert "part of a sentence" in got["why"]["half"] and "part of a sentence" in got["why"]["half at the front"] and "closed" in got["why"]["closed"] and "tells somebody" in got["why"]["an order"] and "at most 120 words" in got["why"]["long summary"]
    assert got["also"] == "# A\n\n## See also\n* [B](b.md)\n* [C](c.md) — on costs\n* not a link\n\n## Sources\nx"
    assert got["one list"] == "Sources agree [E1].\n## Where\nMore [E3]." and got["slugs"] == ["how-do-algorithms-and-online-interactions-affect", "short-one", "x" * 60]
    assert got["lines"] == "* **A:** one [E1].\n* **B:** two [E2].\nNo bullet [E1]. - Not touched."
    assert got["withdrawn"] == "# Q\n\nIt does [E1].\n\nMore [E1].\n"                                  # the bold signs go with the sentence
    assert got["untouched"] and got["undone"] and got["bullet"] == 1 and got["bullets"]
    assert got["numbers"] == ["0.45", "2020", "2846", "3.1"] and got["printed"] == [True, False, True, False]


TAKE_IN = '''
from collections import Counter
TEXT = "We asked whether correcting beliefs lasts. " * 30 + ("In a survey experiment with 1,500 Americans, correcting beliefs lowered hostility by 4 points. After two weeks "
        "the effect on hostility towards the other party had vanished completely. Talking to a member of the other party was not tested here. ")
open("four.txt", "w").write(TEXT)
NOTES = {"answer": "It asked whether correcting beliefs lasts. It lowered hostility by 4 points and the effect was gone after two weeks.", "who": "1,500 Americans", "how": "People read a text. 999 people got nothing.",
         "outcome": "hostility", "design": "survey experiment", "randomized": True, "hostility": "less",
         "findings": [{"finding": "Correcting beliefs lowered hostility by 4 points.", "main": True, "quote": "correcting beliefs lowered hostility by 4 points"},
                      {"finding": "The effect was gone after two weeks.", "main": False, "quote": "After two weeks the effect on hostility towards the other party had vanished completely"},
                      {"finding": "It lowered hostility by 9 points.", "main": False, "quote": "correcting beliefs lowered hostility by 4 points"},
                      {"finding": "It also improved health.", "main": False, "quote": "a sentence that the paper does not contain at all"}], "limits": []}
CALLS = Counter()
def model(system, prompt, tag, max_tokens=0, **k):
    CALLS[tag] += 1
    if tag == "wiki_read": return json.dumps(NOTES), "fake", False
    if tag == "wiki_reread": return json.dumps(dict(NOTES, how="People read a text.")), "fake", False
    if tag == "wiki_route":
        return json.dumps([{"page": "correct-beliefs", "how": "limits", "why": "it does not last"}, {"page": "talk-to-them", "how": "adds", "why": "x"}, {"page": "no-such-page", "how": "adds", "why": "x"},
                           {"page": "new", "how": "adds", "why": "How long do effects last?"}]), "fake", False
    if tag == "wiki_change":
        if "THE PAGE (talk-to-them)" in prompt: return "[]", "fake", False
        return json.dumps([{"find": "**In the United States:** a short text lowered hostility [E1].", "replace": "**In the United States:** a short text lowered hostility [E1, E4], but not for long [E4].", "why": "it does not last"},
                           {"find": "Nothing yet.", "replace": "One study finds that the effect lasts 7 weeks [E4].", "why": "how long"}]), "fake", False
    if tag == "wiki_change_again":
        assert "numbers the source does not print: 7" in prompt
        return json.dumps([{"find": "Nothing yet.", "replace": "All studies agree that it never lasts [E4].", "why": "how long"}]), "fake", False
    if tag == "wiki_second_look":
        return json.dumps([{"n": 2, "problem": "One study, not all.", "better": "One study finds that the effect was gone after two weeks [E4]."}]), "fake", False
    if tag == "wiki_sum":
        assert ("a short text lowered hostility [E1, E4], but not for long" in prompt or "[E1, E3], but not for long" in prompt) and "gone after two weeks" in prompt      # it reads the page as it stands after the change
        return "## In short\\nCorrecting beliefs lowers hostility for 8 weeks in most of the studies that have looked at it so far [E1, E4, E77].", "fake", False
    if tag == "wiki_sum_again":
        assert "studies that the page does not cite: E77" in prompt
        return "Correcting what people believe about the other party lowers hostility [E1, E4].\\nTwo weeks later nothing of it is left [E4]. Talking is another way [E1].", "fake", False
    if tag == "wiki_sum_look":
        assert "Correcting what people believe" not in prompt.split("ITS SUMMARY")[0] and "3. Talking is another way [E1]." in prompt
        return json.dumps([{"n": 1, "problem": "nobody tested that", "better": "Talking may be another way [E1]."}, {"n": 2, "problem": "x", "better": "Two weeks later nothing is left in 7 of 9 countries [E4]."},
                           {"n": 2, "problem": "x", "better": "Delete this sentence: two weeks later nothing of it is left [E4]."}]), "fake", False
    raise AssertionError(tag)
LS.ask = model
'''


def test_a_finding_that_turns_its_abstract_round_is_corrected(folder):
    got = run(folder, '''
import sys
import check_findings as CF
ABSTRACT = {1: "We corrected beliefs about the other party. People who read the corrections were more likely to be angry at the other party (odds ratio = 0.12) than people who read nothing.",
            2: "People talked to a member of the other party. Talking raised warmth by 5 points in all groups that we looked at in this study.",
            3: "We corrected beliefs about the other party once more, with more people this time. Nothing changed in how people felt about the other party."}
CF.MR.corpus = lambda: [{"doi": f"10.1/{n}", "title": "x", "abstract": a} for n, a in ABSTRACT.items()]
def model(system, prompt, tag, max_tokens=0, **k):
    if tag.startswith("check_finding"):
        return json.dumps([{"ref": "E1", "wrong": "the other way round", "quote": "were more likely to be angry at the other party", "right": "People who read corrections were more likely to be angry at the other party.", "direction": "increases outcome"},
                           {"ref": "E2", "wrong": "the number", "quote": "Talking raised warmth by 5 points in all groups", "right": "Talking raised warmth by 9 points.", "direction": "increases outcome"},
                           {"ref": "E3", "wrong": "nothing", "quote": "Nothing changed in how people felt about the other party", "right": "Corrections did not change feelings.", "direction": "null"}]), "fake", False
    if tag == "check_choice":                                       # it stands by the old sentence of E3, whatever the order
        return json.dumps([{"ref": r, "says": "A" if ("A: " + ("People who read" if r == "E1" else "Correcting beliefs changed")) in prompt.split(f"[{r}]")[1].split("ABSTRACT")[0] else "B"} for r in ("E1", "E3")]), "fake", False
    if tag == "hostility": return json.dumps([{"ref": "E1", "hostility": "more"}]), "fake", False
    raise AssertionError(tag)
LS.ask = model; sys.argv = ["check_findings.py", "map"]; CF.main()
E = {e["ref"]: e for e in json.load(open("map/evidence.json"))["evidence"]}
print("RESULT", json.dumps({"E1": [E["E1"][k] for k in ("finding", "said_before", "direction", "hostility")], "others": [E[r]["finding"] for r in ("E2", "E3")], "kept": [[o["ref"], o["corrected"]] for o in json.load(open("map/checked_findings.json"))]}))
''')
    assert got["E1"] == ["People who read corrections were more likely to be angry at the other party.", "Correcting beliefs lowered hostility.", "increases outcome", "more"]
    assert got["others"] == ["Talking raised warmth by 5 points.", "Correcting beliefs changed nothing."]         # a number that the abstract does not have; the old sentence chosen both times
    assert got["kept"] == [["E1", True], ["E3", False]]


def test_a_study_is_called_randomized_only_with_proof(folder):
    got = run(folder, '''
from wiki import card, honest
TEXT = "A sample of 526 voters met for a weekend. A control group of 844 was also recruited. In the second study people were assigned at random to one of two texts."
def look(design, quote):
    o = {"findings": [], "limits": [], "answer": "", "who": "", "how": "", "outcome": "", "design": design, "randomized": quote, "hostility": "less"}
    honest(o, TEXT); head = card({**o, "ref": "E1", "short": "x", "title": "y", "read": "full text"}).split("\\n")[0]
    return [o["randomized"], "randomized)" in head, "do not call it so" in head]
print("RESULT", json.dumps([look("field experiment", True), look("field experiment", "people were assigned at random to one of two texts"), look("field experiment", "voters were assigned at random to the weekend"),
                            look("survey experiment", ""), look("panel survey", "")]))
''')
    assert got == [["", False, True], ["people were assigned at random to one of two texts", True, False], ["", False, True], ["by design", True, False], ["", False, False]]


def test_a_preprint_and_its_article_are_one_study(folder):
    got = run(folder, '''
D = json.load(open("map/evidence.json")); E = D["evidence"]; base = E[0]
add = lambda ref, short, title, doi: E.append({**base, "ref": ref, "short": short, "title": title, "doi": doi})
add("E4", "One et al. (2019)", "Correcting Beliefs About the Other Party: A Test", "10.31219/osf.io/abc12"); add("E5", "One (2023)", "A wholly different paper on trust", "10.31219/osf.io/zz9"); add("E6", "Two (2020)", "Correcting beliefs about the other party", "10.31219/osf.io/zz8")
json.dump(D, open("map/evidence.json", "w")); w = Wiki("map")
w.pages["talk-to-them"] = "# Talk to them\\n\\n## In short\\nIt helps [E4, E1, E2]. It also helps alone [E4]. Two more say so [E2; E5]."; w.save()
print("RESULT", json.dumps({"twin": w.twin, "page": open("map/wiki/talk-to-them.md").read(), "check": w.check()}))
''')
    assert got["twin"] == {"E4": "E1"}                                    # the same author and title; another title or another author is another study
    assert "It helps [E1, E2]. It also helps alone [E1]. Two more say so [E2; E5]." in got["page"] and "- [E4]" not in got["page"]
    assert got["check"]["studies"] == 5 and "E4" not in got["check"]["studies no page cites"]


def test_one_paper_changes_every_page_it_affects_and_leaves_a_trail(folder):
    got = run(folder, TAKE_IN + '''
w = Wiki("map")
new = lambda: [{"title": "Does correcting beliefs last?", "year": 2025, "doi": "10.1/Four", "venue": "A journal", "authors": ["Ann Four", "Bo Five", "Cy Six"], "text": "four.txt"}]
done = take_in(w, new())
page = open("map/wiki/correct-beliefs.md").read(); src = open("map/wiki/sources/E4.md").read(); added = [json.loads(x) for x in open("map/added.jsonl")]
again = take_in(Wiki("map"), new())
print("RESULT", json.dumps({"ref": done[0]["ref"], "pages": [d["page"] for d in done[0]["done"]], "page": page, "src": src, "row": added[0], "rows": len([json.loads(x) for x in open("map/added.jsonl")]), "again": again,
      "index": open("map/wiki/index.md").read(), "log": open("map/wiki/log.md").read(), "talk": open("map/wiki/talk-to-them.md").read(), "check": Wiki("map").check()}))
''')
    assert got["ref"] == "E4" and got["again"] == [] and got["rows"] == 1                             # a paper comes in once
    assert got["pages"] == ["correct-beliefs", "talk-to-them"]                                      # a page that does not exist is not changed
    assert "lowered hostility [E1, E4], but not for long [E4]." in got["page"]
    assert "## In short\nCorrecting what people believe about the other party lowers hostility [E1, E4]. Two weeks later nothing of it is left [E4]. Talking may be another way [E1].\n\n## What" in got["page"]
    assert "gone after two weeks [E4]" in got["page"] and "never lasts" not in got["page"] and "7 weeks" not in got["page"]      # the second look corrected it
    assert "- [E4] [Four et al. (2025)](sources/E4.md). Does correcting beliefs last? https://doi.org/10.1/four" in got["page"]
    assert "[Talk to them](talk-to-them.md)" in got["page"] and "a page that is not there" in got["talk"] and "[[" not in got["talk"]
    assert "by 4 points" in got["src"] and "9 points" not in got["src"] and "health" not in got["src"] and "999" not in got["src"]      # what the text does not bear out is gone
    assert "[Correct beliefs](../correct-beliefs.md), limits: it does not last" in got["src"]
    assert got["row"]["direction"] == "reduces outcome" and got["row"]["hostility"] == "less" and got["row"]["read"] == "full text" and got["row"]["short"] == "Four et al. (2025)"
    assert "(sources/E4.md)" in got["index"] and "The two pages measure different things." in got["index"] and got["index"].index("correct-beliefs.md") < got["index"].index("talk-to-them.md")
    assert "take in | Four et al. (2025), Does correcting beliefs last?" in got["log"] and "a page is wanted: How long do effects last?" in got["log"] and got["log"].startswith("## [20")
    assert got["check"]["dead links"] == [] and got["check"]["studies no page cites"] == ["E3"] and got["check"]["cited"] == 3


def test_what_the_dream_finds_itself_must_be_about_the_topic(folder):
    got = run(folder, TAKE_IN + '''
paper = lambda: [{"title": "Does correcting beliefs last?", "year": 2025, "doi": "10.1/four", "venue": "A journal", "authors": ["Ann Four", "Bo Five"], "text": "four.txt"}]
NOTES["topic"] = "hostility towards the other party, in words the text does not have"
out = take_in(Wiki("map"), paper(), found=True); log = open("map/wiki/log.md").read(); pages = sorted(Wiki("map").pages)
NOTES["topic"] = "the effect on hostility towards the other party had vanished"
done = take_in(Wiki("map"), paper(), found=True)
print("RESULT", json.dumps({"out": out, "log": log, "known": "E4" in Wiki("map").studies, "ref": done[0]["ref"]}))
''')
    assert got["out"] == [] and "not taken in: no passage about dislike between people of different politics" in got["log"]
    assert got["known"] and got["ref"] == "E4"


def test_reading_a_known_study_in_full_corrects_its_record(folder):
    got = run(folder, TAKE_IN + '''
w = Wiki("map"); before = w.studies["E3"]["finding"]
NOTES["hostility"] = "more"
old = model
LS.ask = lambda s, p, tag, *a, **k: (old(s, p, tag)[0].replace("E4", "E3"), "fake", False)
done = take_in(w, [{"ref": "E3", "text": "four.txt"}])
r = Wiki("map").studies["E3"]
import os.path
print("RESULT", json.dumps({"ref": done[0]["ref"], "before": before, "row": r, "added": os.path.exists("map/added.jsonl"), "src": open("map/wiki/sources/E3.md").read()}))
''')
    assert got["ref"] == "E3" and not got["added"]
    assert got["row"]["finding"] == "Correcting beliefs lowered hostility by 4 points." and got["row"]["read"] == "full text" and got["row"]["direction"] == "increases outcome"
    assert got["row"]["from_abstract"]["finding"] == got["before"] == "Correcting beliefs changed nothing." and got["row"]["title"] == "Beliefs again"
    assert got["src"].startswith("# Three (2023): Beliefs again")


def test_an_answer_becomes_a_page_that_is_linked(folder):
    got = run(folder, '''
open("map/treatments.jsonl", "w").write("")
SEARCHED, FIRST, SEEN = [], iter(["After 99 days nothing was left [E1].", "Reviews say it lasts [E1, S18]."]), []
wiki.map_search.search = lambda m, q, n, kinds, **k: [{"kind": "page", "id": "wiki/correct-beliefs.md", "cite": "", "text": "x"}] if kinds == ["page"] else SEARCHED.append(q) or (
    [{"kind": "study", "id": "E3", "cite": "", "text": "x"}, {"kind": "treatment", "id": "T7", "cite": "Two (2022)", "doi": "10.1/2", "text": "They talked for ten minutes."}] if q == "weeks later" else [])
SAID = {"wiki_ask_plan": json.dumps([{"pages": ["talk-to-them", "a-page-that-is-not-there"], "searches": ["weeks later"]}]),      # the model reads the index and says what to look for
        "wiki_ask_again": "# Does it last?\\n\\nNobody has tested how long it lasts [E1].\\n\\nIt lasts for everybody in every country [E1].",
        "wiki_second_look": json.dumps([{"n": 2, "problem": "nobody measured that", "better": "Whether it lasts for anybody was not measured [E1]."}])}
def model(system, prompt, tag, *a, **k):
    SEEN.append((tag, prompt))
    return "# Does it last?\\n\\n" + next(FIRST) if tag == "wiki_ask" else SAID[tag], "fake", False
LS.ask = model
for i in range(2): wiki.ask(Wiki("map"), "Does it last?")
print("RESULT", json.dumps({"page": open("map/wiki/correct-beliefs.md").read(), "talk": open("map/wiki/talk-to-them.md").read(), "answer": open("map/wiki/answers/does-it-last.md").read(), "index": open("map/wiki/index.md").read(),
                            "log": open("map/wiki/log.md").read(), "check": Wiki("map").check(), "searched": SEARCHED, "seen": SEEN}))
''')
    assert got["page"].count("[Does it last?](answers/does-it-last.md)") == got["talk"].count("[Does it last?](answers/does-it-last.md)") == 1 and got["answer"].endswith("https://doi.org/10.1/1\n")
    assert "## Questions that were asked\n\n- **[Does it last?](answers/does-it-last.md)** (1 studies): Nobody has tested" in got["index"]
    assert got["log"].count("question | Does it last?") == 2 and not got["check"]["dead links"]
    assert "99 days" not in got["answer"] and "every country" not in got["answer"] and "was not measured [E1]." in got["answer"] and "corrected: nobody measured that" in got["log"]
    # what the model wants to look for is searched next to the question itself; pages it names are read, and a treatment comes with the ref of its study
    assert got["searched"] == ["Does it last?", "weeks later"] * 2 and "- talk-to-them: Talk to them. " in got["seen"][0][1]
    first = next(p for t, p in got["seen"] if t == "wiki_ask"); assert "# Talk to them" in first and "# Correct beliefs" in first and "[E2] Two (2022). They talked for ten minutes." in first and "[E3] Three (2023)" in first
    again = [p for t, p in got["seen"] if t == "wiki_ask_again"]; assert "numbers the sources do not print: 99" in again[0] and "refs that are no study of the map: S18" in again[1]


def test_a_text_is_read_only_when_it_is_the_right_paper(folder):
    got = run(folder, '''
import derive_structure as DS
r = {"title": "Affect, Not Ideology: The Heterogeneous Effects of Partisan Cues", "authors": ["Sam Fuller"]}
pages = "[[PAGE 1]]\\n{}\\n[[PAGE 2]]\\n" + "word " * 2000
print("RESULT", json.dumps({
    "same": DS.same_work(pages.format("AFFECT, NOT IDEOLOGY: THE HETERO- GENEOUS EFFECTS OF PARTISAN CUES"), r),
    "preprint": DS.same_work(pages.format("The Heterogeneous Effects of Partisan Cues Are About Affect. Sam Fuller"), r),
    "another": DS.same_work(pages.format("Affect, Not Ideology: A Social Identity Perspective on Polarization. Shanto Iyengar. Partisan cues, effects, heterogeneous"), r),
    "appendix": DS.same_work("Online Appendix " + r["title"] + " Sam Fuller", r),
    "whole": DS.whole(pages), "preview": DS.whole("[[PAGE 1]]\\n" + "word " * 2000)}))
''')
    assert got == {"same": True, "preprint": True, "another": False, "appendix": False, "whole": True, "preview": False}


def test_many_papers_at_once_change_a_page_in_groups(folder):
    got = run(folder, TAKE_IN + '''
import wiki as WW
seen = []
WW.route = lambda w, p: [{"page": "correct-beliefs", "how": "adds", "why": "it is new"}]
def change(w, n, ps, way):
    ps = ps if isinstance(ps, list) else [ps]; seen.append([p["ref"] for p in ps])
    return {"page": n, "how": way["how"], "why": way["why"], "made": [{"find": "x [E1]", "replace": f"x [E1, {ps[0]['ref']}]", "why": "more"}], "refused": [], "second look": []}
WW.change = change; WW.sum_up = lambda w, n: ""
new = [{"title": f"Does correcting beliefs last, part {c}?", "year": 2025, "doi": f"10.1/p{c}", "venue": "A journal", "authors": ["Ann Four", "Bo Five"], "text": "four.txt"} for c in "abc"]
done = take_in(Wiki("map"), new, together=2)
print("RESULT", json.dumps({"seen": seen, "made": {d["ref"]: [len(x["made"]) for x in d["done"]] for d in done}, "how": done[0]["done"][0]["how"]}))
''')
    assert got["seen"] == [["E4", "E5"], ["E6"]] and got["made"] == {"E4": [1], "E5": [0], "E6": [1]} and got["how"] == "adds"      # a change counts only for the paper it names
