"""The map in the files of the literature-review workflow (tools/map_build/explain.py) with a made-up model: what is checked, counted and written. No network."""
import shutil

from .conftest import ROOT
from .test_map_wiki import folder, run  # noqa: F401

DRIVER = '''
import csv, re
from collections import Counter
LS.OUT = LS.OUT; LS.CACHE.mkdir(parents=True, exist_ok=True); LS.embed = embed
doc = json.load(open("map/evidence.json"))
doc["evidence"] += [dict(doc["evidence"][0], ref=f"E{n}", doi=f"10.1/{n}", title=f"Beliefs, study {n}", year=2010 + n, citations=n) for n in range(4, 8)]
for e in doc["evidence"]:
    if e["ref"] in ("E2", "E7"): e["hostility"] = "unsure"
json.dump(doc, open("map/evidence.json", "w"))
open("map/treatments.jsonl", "w").write(json.dumps({"doi": "10.1/1", "name": "Facts", "outcome": "partisan animosity", "what_participants_did": "read the facts"}) + "\\n")
head = "level,card,what,estimate,metric,metric_family,number,interval,k_or_n,direction,work,cite,quote\\n"
open("map/benchmarks.csv", "w").write(head + "one treatment,,Facts on partisan animosity,-4.2 pp,pp,percentage points,-4.2,,900,reduces outcome,10.1/1,One (2021),q\\none treatment,,Facts on voting,3 pp,pp,percentage points,3,,900,reduces outcome,10.1/1,One (2021),q\\n\\"pooled, from a synthesis\\",,all,1,pp,percentage points,1,,,,R01,x,q\\n")
open("map/reviews.csv", "w").write("key,year,read\\nR01,2015,pdf at hand\\n")
json.dump({"named_by_syntheses": [{"gap": "Nobody tested whether correcting beliefs lasts.", "quote": "q", "review": "R01"}, {"gap": "More countries are needed.", "quote": "q", "review": "R01"}]}, open("map/gaps.json", "w"))
import explain as X
class Answer:
    status_code = 200
    def json(self): return [{"paperId": f"s2-{n}", "title": "t", "abstract": ("An abstract that stays private. " * 9) if n == 1 else None, "authors": [{"name": "Ann One"}, {"name": "Bo Two"}], "citationCount": n} for n in range(1, 8)]
X.requests.post = lambda *a, **k: Answer()
CALLS = Counter()
def coding(r, result="decreases", evidence="causal: randomized", predictor="corrected beliefs"):
    return {"paperId": r, "role": "outcome", "design": "survey experiment", "context": "US", "future_directions": [], "explanations": [{"predictor": predictor, "predictor_as_studied": "facts about the other party", "finding": "less hostility", "evidence": evidence, "result": result}]}
def model(system, prompt, tag, room=0, **k):
    CALLS[tag] += 1
    if tag == "explain_names": a = {"synonyms": ["partisan hostility"]}
    elif tag == "explain_code":
        if "Full text (shortened)" in prompt:
            assert "We ask for longer studies." in prompt and "Old paper" not in prompt and len(prompt) < 45000
            ref = re.search(r"paperId: (E\\\\d+)", prompt)[1]; c = coding(ref); c["explanations"] += coding(ref, "null", predictor="lack of contact")["explanations"]; a = [c]
        elif "earlier coding" in prompt: assert "other reader" in prompt or "does not name" in prompt; a = [coding(r) for r in re.findall(r"paperId: (E\\\\d+)", prompt)]
        else: a = [coding(r, **({"result": "increases"} if r == "E1" else {"predictor": "intervention"} if r == "E4" else {"result": "null"} if r == "E3" else {"predictor": "lack of contact", "result": "increases"} if r in ("E2", "E7") else {})) for r in re.findall(r"paperId: (E\\\\d+)", prompt)]
    elif tag.startswith("explain_book"): a = [{"family": "beliefs", "name": "accurate beliefs about opponents", "definition": "How right people are about the other side."}, {"family": "contact", "name": "contact with opponents", "definition": "How much people meet the other side."},
                                              {"family": "x", "name": "other factors", "definition": "Everything that is left over."}, {"family": "x", "name": "partisan animosity of friends", "definition": "The hostility of other people."}]
    elif tag.startswith("explain_sort"):
        book = dict(re.findall(r"(?m)^(C\\\\d+) = ([a-z ]+)", prompt)); code = lambda w: next(c for c, n in book.items() if w in n)
        a = [{"no": int(n), "code": code("contact") if "contact" in t else code("accurate"), "reversed": "lack of" in t} for n, t in re.findall(r"(?m)^(\\\\d+)\\\\. (.+)$", prompt.split("Predictors:")[1])]
    elif tag == "explain_theme_name": a = {"theme": "Duration", "summary": "Do effects last?"}
    elif tag == "explain_later": a = [{"gap": "G1", "by": ["E7", "E99"], "how": "part", "why": "lasted a week"}, {"gap": "G2", "by": [], "how": "none", "why": ""}]
    elif tag == "explain_discussion": return "### Overview\\\\nCorrect beliefs lower hostility [E1, E98]. Nothing else [E97].", "m", False
    elif tag == "explain_predictor": a = {"predictor": "correct beliefs", "predictor_definition": "knowing the facts", "predictor_terms": ["facts"], "opposite_terms": ["misperception"], "mechanism_terms": ["threat"]}
    elif tag == "explain_link": a = [{"paperId": r, "finding_no": 1, "note": "close", "predictor_match": "same" if r != "E5" else "none", "outcome_match": "same", "relevance": "not_relevant" if r == "E7" else "direct"} for r in re.findall(r"paperId: (E\\\\d+)", prompt)]
    else: a = []
    return json.dumps(a), "m", False
LS.ask = model
def full_text(m): return ("Intro\\nResults\\n" + "long text " * 9000 + "\\nWe ask for longer studies.\\nReferences\\nOld paper", "pdf at hand") if m["doi"] in ("10.1/5", "10.1/6") else (None, None)
X.DS.full_text = full_text
r = X.Review("map"); r.code(); r.read_full(); r.write(); r.link("Facts lower threat", "facts")
r2 = X.Review("map"); before = dict(CALLS); r2.code()
rows = lambda f: list(csv.DictReader(open("map/workflow/" + f)))
text = lambda f: open("map/workflow/" + f).read()
print("RESULT", json.dumps({"coded": json.loads(text("steps12_concept/explanations_coded.json"))["coded"], "F": rows("steps12_concept/explanation_findings.csv"), "C": rows("steps12_concept/explanation_clusters.csv"), "E": rows("steps12_concept/explanation_effects.csv"), "P": rows("steps12_concept/all_papers.csv"),
    "result": json.loads(text("steps12_concept/result.json")), "themes": json.loads(text("steps12_concept/directions_themes.json")), "full": json.loads(text("steps12_concept/explanations_coded_fulltext.json")), "gaps": json.load(open("map/gaps.json")), "review": text("literature_review.md"), "bib": text("steps12_concept/key_papers.bib"), "talk": json.loads(text("steps12_concept/explanations_synthesis.json")),
    "link": rows("step5_link/facts/coded_studies.csv"), "three": json.loads(text("step5_link/facts/result.json")), "again": CALLS["explain_code"] - before["explain_code"], "all": "".join(p.read_text() for p in __import__("pathlib").Path("map/workflow").rglob("*") if p.is_file())}))
'''.replace("\\\\\\\\", "\\\\")


def test_the_map_is_written_in_the_files_of_the_workflow(folder):  # noqa: F811
    [shutil.copy(ROOT / "tools" / "map_build" / f, folder) for f in ("explain.py", "concept_names.py", "workflow_dirs.py")]
    (folder / "study.yaml").write_text("dv_name: partisan animosity\nconcept_definition: dislike of the other party\nsurvey_question: How warm?\nresponse_options: [Cold, Warm]\n")
    d = run(folder, DRIVER.replace("\\\\", "\\"))
    # a study read the other way round than the map, and a label that names nothing, are asked again
    assert d["coded"]["s2-1"]["key"] == "E1" and d["coded"]["s2-1"]["asked again"] and d["coded"]["s2-1"]["explanations"][0]["result"] == "decreases" and d["coded"]["s2-4"]["explanations"][0]["predictor"] == "corrected beliefs" and d["again"] == 0
    # two studies have a full text: it adds a null result that the abstract left out, in the workflow's own file
    assert set(d["full"]["coded"]) == {"s2-5", "s2-6"} and d["full"]["based_on"]["max_chars"] == 40000 and len(d["coded"]["s2-5"]["explanations"]) == 1 and sum(f["key"] == "E5" for f in d["F"]) == 2
    assert d["result"]["explanations"]["tier"] == "slow" and d["result"]["explanations"]["n_full_texts"] == 2 and d["result"]["explanations"]["files"]["coded_fulltext"] == "explanations_coded_fulltext.json"
    c = {x["cluster"]: x for x in d["C"]}; assert set(c) == {"accurate beliefs about opponents", "contact with opponents"}      # a catch-all and a name of the concept itself are no explanation
    a = c["accurate beliefs about opponents"]; assert (a["studies"], a["dec"], a["nul"], a["verdict_causal"]) == ("5", "4", "1", "confident: decreases")
    assert (c["contact with opponents"]["dec"], c["contact with opponents"]["verdict"]) == ("2", "mostly null")          # lack of contact raises it = contact lowers it; the two full texts add two nulls
    assert a["lowered_by_pp_median"] == "4.2" and a["lowered_by_pp_n"] == "1" and [e["on_concept"] for e in d["E"]] == ["TRUE", "FALSE"]      # an effect on voting is no effect on hostility
    assert d["result"]["step"] == 1 and d["result"]["files"]["papers"] == "all_papers.csv" and d["result"]["names_all"] == ["partisan animosity", "partisan hostility"] and d["result"]["desired_direction"] == "decrease"
    assert {"paperId", "key", "predictor", "cluster", "polarity", "cluster_result", "causal", "evidence", "result"} <= set(d["F"][0]) and d["P"][0]["paperId"] == "s2-1" and d["P"][0]["authors"] == "Ann One; Bo Two"
    assert "stays private" not in d["all"]                                                                            # abstracts are not published
    g = d["gaps"]["named_by_syntheses"]; assert [x["theme"] for x in g] == ["Duration", "Duration"] and g[0]["worked_on"] == {"by": ["E7"], "how": "part", "why": "lasted a week"} and g[1]["worked_on"] is None
    assert "E98" not in d["talk"]["generated"]["discussion_markdown"] and "Nothing else." in d["talk"]["generated"]["discussion_markdown"]
    assert "## Over-studied or mainstream causal links" in d["review"] and "4.2 pp (median of 1)" in d["review"] and "1 of 2 requests with no later study" in d["review"] and "\n## References\n" in d["review"]
    assert "@article{E1," in d["bib"] and "author = {Ann One and Bo Two}" in d["bib"]
    used = {x["step1_key"]: x for x in d["link"]}; assert "E7" not in used and used["E1"]["effect_sizes"].startswith("Facts: -4.2 pp") and used["E5"]["relevance_used"] == "adjacent_predictor" and used["E5"]["flags"]
    assert d["three"]["n_relevant"] == len(used) == 6 and d["link"][0]["key"] == "S1"


def test_a_key_the_model_made_up_is_dropped_from_the_discussion(folder):  # noqa: F811
    for f in ("explain.py", "concept_names.py", "workflow_dirs.py"):
        shutil.copy(ROOT / "tools" / "map_build" / f, folder)
    got = run(folder, '''
import explain
print("RESULT", json.dumps(explain.known_keys("Contact helps [P3, E2339] and talk too [E1; E99]. E2339 says so.", {"E1": 1, "P3": 1})))
''')
    assert "E2339" not in got and "E99" not in got and "[P3]" in got and "[E1]" in got


def test_a_predictor_that_is_the_concept_itself_is_flagged(folder):  # noqa: F811
    for f in ("explain.py", "concept_names.py", "workflow_dirs.py"):
        shutil.copy(ROOT / "tools" / "map_build" / f, folder)
    got = run(folder, '''
import explain
r = explain.Review.__new__(explain.Review); r.names = ["affective political polarization", "partisan animosity", "affective polarization"]
said = ["election-specific affective polarization", "level of affective polarisation (thermometer gap)", "partisan animosity.", "traditional media fostering affective polarization",
        "interventions aimed at reducing partisan animosity", "exposure to content showing partisan animosity", "affective polarization among elites", "ideological distance"]
print("RESULT", json.dumps([r.is_concept(t) for t in said]))
''')
    assert got == [True, True, True, False, False, False, False, False]
