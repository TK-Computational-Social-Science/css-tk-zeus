"""A neighbouring topic in the map (tools/map_build/around.py): what is searched, kept apart and counted, with a made-up model and no network."""
import json
import shutil

import pytest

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
    for f in ("explain.py", "concept_names.py", "around.py", "workflow_dirs.py"):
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


def topic_folder(map_folder, name, effects, report="_Made 2026-12-17. 40 papers found in Semantic Scholar and OpenAlex, 30 with an abstract; 12 test effects._"):
    """a topic as around.py leaves it, written by hand: no model, no network"""
    import csv
    d = map_folder / "around" / name; d.mkdir(parents=True)
    (d / "topic.json").write_text(json.dumps({"topic": name.replace("-", " "), "definition": "What  counts.", "model": "vllm/x/Reader-1"}), encoding="utf-8")
    (d / "report.md").write_text(f"# {name}\n\n{report}\n", encoding="utf-8")
    cols = ["key", "ref_in_map", "cause_as_studied", "cause_is", "outcome_as_measured", "finding", "near", "evidence", "causal", "kind_result", "counted"]
    for f, rows, head in (("effects.csv", effects, cols), ("outcomes.csv", [{"outcome": "turnout"}, {"outcome": "ungrouped"}], ["outcome"])):
        with (d / f).open("w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, fieldnames=head); w.writeheader(); w.writerows(rows)
    return d


def effect(key, result, near="the concept itself", causal="TRUE", counted="TRUE", cause="attack ads", outcome="hostility", evidence="causal: randomized", ref=""):
    return {"key": key, "ref_in_map": ref, "cause_as_studied": cause, "cause_is": "the topic", "outcome_as_measured": outcome, "finding": "f", "near": near,
            "evidence": evidence, "causal": causal, "kind_result": result, "counted": counted}


def load_index():
    import importlib.util
    s = importlib.util.spec_from_file_location("around_index", ROOT / "tools" / "map_build" / "around_index.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def test_the_topics_page_counts_studies_on_the_maps_own_concept(tmp_path):
    A = load_index()
    topic_folder(tmp_path, "attack-ads", [
        effect("p1", "increases", ref="E1"), effect("p1", "decreases"),                    # one study, two results: mixed
        effect("p2", "increases", causal="FALSE", evidence="correlational: cross-sectional"),
        effect("p3", "increases", near="another outcome", outcome="turnout"),              # not the map's concept
        effect("p4", "increases", counted="FALSE"),                                        # one kind against another: around.py does not count it
        effect("p5", "not reported"), effect("p6", "decreases", evidence="review of other studies")])
    (tmp_path / "around" / "half-done").mkdir()                                            # around.py has not finished here: left out, no error
    x = A.topics(tmp_path); assert [t["name"] for t in x] == ["attack-ads"]
    assert (x[0]["found"], x[0]["testing"], x[0]["effects"], x[0]["in_map"], x[0]["outcomes"], x[0]["marked"]) == ("40", "12", 7, 1, 1, 3)
    assert dict(x[0]["own"]) == {"mixed/conditional": 1, "increases": 1} and dict(x[0]["own_causal"]) == {"mixed/conditional": 1}
    t = A.table(tmp_path)
    assert "as coded, not read" in t[0] and "| [attack ads](around/attack-ads/report.md) | 40 | 12 | 7 | 3 | 2: 1 ↑ · 0 ↓ · 0 null · 1 mixed | 1: 0 ↑ · 0 ↓ · 0 null · 1 mixed |" == t[2]
    assert A.topics(tmp_path / "no_such_map") == [] and "What  counts" not in A.page(tmp_path) and "What counts." in A.page(tmp_path)


def test_a_reading_of_the_rows_decides_what_is_counted_and_the_notes_stay(tmp_path):
    import csv
    A = load_index()
    topic_folder(tmp_path, "false-beliefs", [effect("p1", "decreases", cause="a correction"), effect("p2", "increases", outcome="opinion gap"),
                                             effect("p3", "null"), effect("p4", "increases")])
    with (tmp_path / "around" / "own_concept_read.csv").open("w", encoding="utf-8", newline="") as h:
        w = csv.writer(h); w.writerow(["topic", "key", "cause_as_studied", "outcome_as_measured", "reading"])
        w.writerow(["false-beliefs", "p1", "a correction", "hostility", "holds, direction turned round: a correction was coded as the topic"])
        w.writerow(["false-beliefs", "p2", "attack ads", "opinion gap", "another outcome"]); w.writerow(["false-beliefs", "p3", "attack ads", "hostility", "holds"])
    x = A.topics(tmp_path)[0]
    assert dict(x["own"]) == {"increases": 2, "null": 1} and x["unread"] == 1 and x["marked"] == 4      # p1 turned round, p2 out, p4 not read: counted as coded and said so
    t = A.table(tmp_path, ""); assert "that hold when read" in t[0] and "| 4 (1 not read) | 3: 2 ↑ · 0 ↓ · 1 null · 0 mixed |" in t[2]
    f = tmp_path / "around" / "README.md"; f.write_text(A.page(tmp_path) + "## Notes\n\nRead by hand: two rows were wrong.\n", encoding="utf-8")
    again = A.page(tmp_path); assert again.count("## Notes") == 1 and again.rstrip().endswith("Read by hand: two rows were wrong.")


# The repository's map is data, not in git: `python tools/fetch_memory_map_data.py evidence tables around index`.
@pytest.mark.skipif(not all((ROOT / "memory_maps" / "polarization_affect" / f).exists() for f in ("evidence.json", "findings.csv", "around", "index")),
                    reason="memory map missing: run python tools/fetch_memory_map_data.py evidence tables around index")
def test_the_front_page_of_the_map_lists_its_topics():
    import subprocess, sys
    m = ROOT / "memory_maps" / "polarization_affect"
    got = subprocess.run([sys.executable, str(ROOT / "tools" / "map_build" / "read_map.py"), str(m)], capture_output=True, text=True, check=True).stdout
    assert got == (m / "MAP.md").read_text(encoding="utf-8")                                 # the front page in the repository is the one the script writes
    assert "## Neighbouring topics" in got and "(around/README.md)" in got.split("\n")[2] and got.count("](around/") >= 2
    assert (m / "around" / "README.md").read_text(encoding="utf-8") == load_index().page(m)   # and so is the topics page, notes included
    assert S.missing(m) == 0                                                                  # every topic study is in the search index
