"""A neighbouring topic in the map (tools/map_build/around.py): what is searched, kept apart and counted, with a made-up model and no network."""
import json
import shutil

from zeus import map_search as S

from .conftest import ROOT
from .test_map_wiki import folder, run  # noqa: F401

DRIVER = '''
import csv, re, sys
import around as A
LS.CACHE.mkdir(parents=True, exist_ok=True)
long = lambda s: s + " In politics, attack ads are studied here at some length." * 5
def cget(url, params, headers, tag):
    if tag == "s2":
        return {"data": [{"paperId": f"p{n}", "title": f"Attack study {n}", "abstract": None if n == 6 else long("Study."), "year": 2000 + n, "venue": "J", "authors": [{"name": "Ann One"}], "citationCount": 10 - n, "externalIds": {"DOI": f"10.1/{n}"}} for n in range(1, 8)]}
    if params["filter"].startswith("doi:"):
        assert params["filter"] == "doi:10.1/6"; return {"results": [{"doi": "https://doi.org/10.1/6", "abstract_inverted_index": {w + str(i): [i] for i, w in enumerate(["word"] * 60)}}]}
    return {"meta": {"next_cursor": None}, "results": [{"id": "https://openalex.org/W9", "doi": "https://doi.org/10.1/1", "title": "Attack study 1", "publication_year": 2001, "cited_by_count": 9, "authorships": []},
                                                       {"id": "https://openalex.org/W10", "doi": None, "title": "A book without abstract", "publication_year": 1999, "cited_by_count": 99, "authorships": []}]}
LS.cget = cget
def effect(o, result, near="another outcome", evidence="causal: randomized", cause="the topic"): return {"cause_as_studied": "attack ads", "cause_is": cause, "outcome_as_measured": o, "finding": "f", "outcome": o, "evidence": evidence, "result": result, "near": near}
def model(system, prompt, tag, room=0, **k):
    if tag == "around_topic": a = {"definition": "Attacks on an opponent.", "terms": ["attack ads", "mudslinging"], "domain_words": ["politic*", "attack*"]}
    elif tag == "around_code":
        a = []
        for r in re.findall(r"paperId: (\\\\S+)", prompt):
            n = int(r[1:]); fx = [effect("turnout" if n % 2 else "abstention", "decreases" if n % 2 else "increases")] + ([effect("out-party hostility", "increases", "the concept itself")] if n == 1 else []) + ([effect("votes", "up"), effect("turnout", "increases", cause="something else")] if n == 2 else []) + ([effect("turnout", "increases", cause="one kind of it against another")] if n == 3 else []) + ([effect("number of attack ads", "increases")] if n == 4 else [])
            a.append({"paperId": r, "role": "tests effects" if n < 7 else "not about the topic", "design": "survey experiment", "context": "US", "effects": fx, "future_directions": []})
    elif tag == "around_outcomes": a = [{"name": "turnout", "definition": "Voting or not."}, {"name": "partisan attitudes", "definition": "Dislike."}, {"name": "other outcomes", "definition": "Rest."}, {"name": "the topic itself", "definition": "Attack ads."}]
    elif tag == "around_one_way": assert "partisan attitudes" in prompt and "turnout" not in prompt; a = [{"old": "partisan attitudes", "name": "hostility", "definition": "Dislike.", "more_means": "they dislike each other more"}]
    elif tag == "around_sort": a = [{"no": int(n), "code": "C2" if "hostility" in t else "C3" if "number of" in t else "C1"} for n, t in re.findall(r"(?m)^(\\\\d+)\\\\. (.+)$", prompt)]
    elif tag == "around_direction": a = [{"no": int(n), "outcome": "unclear" if "study 5" in t else "less" if "TURNOUT" in t else "more"} for n, t in re.findall(r"(?m)^(\\\\d+)\\\\. ([A-Z].+)$", prompt)]
    return json.dumps(a), "m", False
LS.ask = model
sys.argv = ["around.py", "map", "attack ads"]; A.main()
d = "map/around/attack-ads/"; rows = lambda f: list(csv.DictReader(open(d + f)))
print("RESULT", json.dumps({"topic": json.load(open(d + "topic.json")), "F": rows("effects.csv"), "O": rows("outcomes.csv"), "report": open(d + "report.md").read()}))
'''


def test_a_neighbouring_topic_keeps_the_outcome_that_was_measured(folder):  # noqa: F811
    for f in ("explain.py", "concept_names.py", "around.py"):
        shutil.copy(ROOT / "tools" / "map_build" / f, folder)
    d = run(folder, DRIVER.replace("\\\\", "\\"))
    assert d["topic"]["terms"] == ["attack ads"] and d["topic"]["terms_no_paper_uses"] == ["mudslinging"]      # a term that no paper uses is not searched
    assert d["topic"]["domain_words"] == ["politic*"]                                                        # a word of the terms themselves keeps nothing out
    o = {x["outcome"]: x for x in d["O"]}; assert set(o) == {"turnout", "hostility"}      # a name that could mean both directions is replaced
    assert (o["turnout"]["studies"], o["turnout"]["dec"], o["turnout"]["verdict"]) == ("6", "6", "confident: decreases")      # one kind against another, another cause and the topic as its own outcome are not counted; more abstention = less turnout; study 6 got its abstract from OpenAlex
    assert o["hostility"]["verdict"] == "too few studies" and o["hostility"]["near"] == "the concept itself"
    assert not any(e["result"] == "up" for e in d["F"]) and [e["ref_in_map"] for e in d["F"] if e["key"] == "p1"][0] == "E1"      # a value that is not allowed is left out; a study of the map is marked
    assert "A book without abstract" in d["report"] and "word1" not in json.dumps(d)                             # what could not be read is named; abstracts are not published
    found = [r for r in S.entries(folder / "map") if r["kind"] == "around"]
    assert len(found) == 6 and found[0]["id"] == "attack-ads:E1" and "-> turnout (another outcome): decreases" in found[0]["text"]
