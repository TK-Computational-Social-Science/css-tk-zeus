"""The scripts that build a memory map (tools/map_build): what can be checked without a model or the network."""
import re
import runpy
import shutil
import subprocess
import sys

import pytest

from .conftest import ROOT

BUILD = ROOT / "tools" / "map_build"
SCRIPTS = ["lit_search.py", "map_evidence.py", "build_map.py", "check_map.py"]
SCOPES = sorted((BUILD / "scopes").glob("*.py"))


def test_every_scope_defines_what_the_scripts_read():
    used = set()
    for s in SCRIPTS:
        code = (BUILD / s).read_text(encoding="utf-8")
        compile(code, s, "exec")                                   # it is valid Python
        used |= set(re.findall(r"\bSC\.([A-Z_]+)", code))
    assert len(used) > 15 and len(SCOPES) == 3
    for f in SCOPES:
        scope = runpy.run_path(str(f))
        assert not used - set(scope), f"{f.name} lacks {sorted(used - set(scope))}"
        assert scope["NAME"] == f.stem and (ROOT / "memory_maps" / f.stem / "evidence.json").is_file()
        assert set(scope["CLAIM_TITLES"]) == set(scope["CLAIMS"]) and scope["SECTIONS"]
        re.compile(scope["CORE"])


@pytest.mark.parametrize("scope", SCOPES, ids=lambda f: f.stem)
def test_the_pages_of_a_map_are_what_the_build_writes_from_its_evidence(scope, tmp_path):
    """build_map.py uses no model: from the evidence.json of a map it must give that map's pages, byte for byte.
    (README.md is written by tools/map_readme.py afterwards, and brief.md comes from the search.)"""
    the_map = ROOT / "memory_maps" / scope.stem
    (tmp_path / "memory_map").mkdir()
    shutil.copy(BUILD / "build_map.py", tmp_path)
    shutil.copy(scope, tmp_path / "scope.py")
    shutil.copy(the_map / "evidence.json", tmp_path / "memory_map")
    out = subprocess.run([sys.executable, "build_map.py"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0 and "MAP_PAGES" in out.stdout, out.stderr[-500:]
    pages = ["contested.md", "gaps.md", "designs.md"] + sorted(f"sections/{p.name}" for p in (the_map / "sections").glob("*.md"))
    assert len(pages) >= 8
    for p in pages:
        assert (tmp_path / "memory_map" / p).read_bytes() == (the_map / p).read_bytes(), f"{scope.stem}/{p}"
    built = {f"sections/{p.name}" for p in (tmp_path / "memory_map" / "sections").glob("*.md")}
    assert built == {p for p in pages if p.startswith("sections/")}


HICCUP = '''
import concurrent.futures as cf, json, sys, time
import lit_search as LS


class NoWait:
    def wait(self):
        pass


LS.TH["text"] = NoWait()
back_at = time.time() + float(sys.argv[1])


def service(system, prompt, max_tokens):
    if time.time() < back_at:
        raise RuntimeError("HTTP 500: Connection error")
    return "[1]", "stop"


LS._scicloud = service
with cf.ThreadPoolExecutor(8) as ex:
    got = list(ex.map(lambda i: LS.ask("s", f"p{i}", "t")[0], range(8)))
print("RESULT", json.dumps({"answered": sum(1 for g in got if g), "stopped": LS._ABORT[0]}))
'''


@pytest.mark.parametrize("down_for, waits, answered, stopped", [
    (0.3, 6, 8, False),        # a hiccup: eight parallel calls fail in the same instant, the next try succeeds
    (3.0, 6, 8, False),        # an outage longer than one rest of the model: the calls wait and go on
    (1000, 1, 0, True),        # the service stays down: the run stops and says so
], ids=["hiccup", "outage", "down"])
def test_a_short_failure_of_the_text_model_does_not_end_a_run(down_for, waits, answered, stopped, tmp_path):
    """On 16 December 2026 eight parallel calls failed in one second; that counted as three failures in a row, the only
    model was put aside for ten minutes and the search stopped with 1,650 candidates unjudged."""
    import json
    import os
    shutil.copy(BUILD / "lit_search.py", tmp_path)
    shutil.copy(SCOPES[0], tmp_path / "scope.py")
    (tmp_path / "driver.py").write_text(HICCUP)
    env = dict(os.environ, HOME=str(tmp_path), MAP_ENGINES="glm", MAP_RETRY_PAUSE="0.2", MAP_GLM_FAIL_SPAN="0.5",
               MAP_GLM_REST="1", MAP_GLM_WAITS=str(waits), SCICLOUD_API_KEY="not-a-key")
    out = subprocess.run([sys.executable, "driver.py", str(down_for)], cwd=tmp_path, capture_output=True, text=True, env=env, timeout=120)
    line = [x for x in out.stdout.splitlines() if x.startswith("RESULT ")]
    assert out.returncode == 0 and line, out.stderr[-800:]
    assert json.loads(line[-1][7:]) == {"answered": answered, "stopped": stopped}, out.stdout[-1500:]


RECORDS = '''
import csv, json, sys
import lit_search as LS

TEXT = ("[[PAGE 1]]\\nThis review sorts interventions into three families: correcting misperceptions, intergroup contact and "
        "common identity appeals. Across 40 experiments the pooled effect on partisan animosity was d = 0.12 with wide variation. "
        "Evidence on durability is missing because few studies measure outcomes after two weeks. Participants in the correction "
        "arm read the following text: Most supporters of the other party hold views much closer to yours than you think they do. "
        "The correction arm lowered out-party animosity by 4.2 points on the 0 to 100 thermometer relative to the control group. ") * 40
ANSWERS = {
 "rev2": {"type_of_work": "meta-analysis", "covers": "experiments on partisan animosity", "search_end_year": 2023, "n_studies": 40,
          "typologies": [{"of": "treatments", "name": "", "categories": [
              {"label": "Correcting misperceptions", "meaning": "m", "quote": "correcting misperceptions, intergroup contact and common identity appeals"},
              {"label": "Invented family", "meaning": "m", "quote": "a sentence that the text does not contain at all anywhere"}]}],
          "conclusions": [{"statement": "Effects are small.", "status": "established", "basis": "pooled estimate",
                           "quote": "the pooled effect on partisan animosity was d = 0.12 with wide variation"}],
          "pooled_effects": [{"relation": "treatments on animosity", "estimate": "d = 0.12", "metric": "d", "interval": "", "k": 40,
                              "quote": "the pooled effect on partisan animosity was d = 0.12 with wide variation"},
                             {"relation": "made up", "estimate": "d = 0.55", "metric": "d", "interval": "", "k": 3,
                              "quote": "Across 40 experiments the pooled effect on partisan animosity was"}],
          "gaps": [{"gap": "durability", "quote": "Evidence on durability is missing because few studies measure outcomes after two weeks"}]},
 "find": [{"i": 0, "predictor_as_studied": "correction of misperceptions", "outcome_as_studied": "out-party thermometer",
           "key_finding": "The correction reduced out-party animosity.", "context": "United States", "design": "survey experiment",
           "causal_identification": "observational with controls", "direction": "null", "outcome_match": "same", "effect_size": "9.9 points",
           "quote": "a correction of misperceptions reduced animosity toward the other party"}],
 "full": {"sample": "United States, 2,000 adults", "outcome_measures": [{"name": "thermometer", "wording": "", "scale": "0-100"}],
          "treatments": [{"name": "Correction", "what_participants_did": "read a short text", "control": "no text", "outcome": "out-party animosity",
                          "stimulus_text": "Most supporters of the other party hold views much closer to yours than you think they do.",
                          "estimate": "4.2 points", "metric": "points on a 0-100 thermometer", "interval": "", "n": "2000", "direction": "reduces outcome",
                          "quote": "The correction arm lowered out-party animosity by 4.2 points on the 0 to 100 thermometer"},
                         {"name": "Invented arm", "what_participants_did": "watched a film", "control": "no film", "outcome": "animosity",
                          "stimulus_text": "", "estimate": "7 points", "metric": "points", "interval": "", "n": "", "direction": "reduces outcome",
                          "quote": "a result that is reported nowhere in the text of this paper at all"}]}}
LS.ask = lambda system, prompt, tag, max_tokens=0, **kw: (json.dumps(ANSWERS[tag.rstrip("1")]), "fake/model", False)

import derive_structure as DS
DS.full_text = lambda r: (TEXT, "pdf at hand")
import map_records as MR

for stage in ("reviews", "findings", "fulltext", "tables"):
    assert MR.STAGES[stage]() == 0, stage
rv = next(iter(MR.rload_all("reviews.json").values()))
f = next(iter(MR.rload_all("findings_abs.json").values()))
ex = next(iter(MR.rload_all("experiments.json").values()))
bench = list(csv.DictReader(open(MR.REC / "map" / "benchmarks.csv")))
print("RESULT", json.dumps({
    "type": rv["type_of_work"], "categories": [c["label"] for t in rv["typologies"] for c in t["categories"]],
    "pooled": [e["estimate"] for e in rv["pooled_effects"]], "dropped": rv["quotes_dropped"],
    "flags": f["flags"], "effect_size": f["effect_size"], "quote_found": f["quote_found"],
    "arms": [t["name"] for t in ex["treatments"]], "wording": bool(ex["treatments"][0]["stimulus_text"]),
    "bench": sorted((b["level"], b["estimate"], b["metric_family"]) for b in bench)}))
'''


def test_records_of_a_map_keep_only_what_stands_in_the_source(tmp_path):
    """No person signs the records, so the script does: a category, a conclusion, a pooled effect, a treatment or its
    wording is kept only when its quote stands in the text read, a number only when the text prints it, and the labels
    of a finding are compared with the finding the model itself wrote."""
    import json
    import os
    if not (BUILD / "map_records.py").is_file():
        pytest.skip("map_records.py is not in this checkout")
    for f in ("lit_search.py", "derive_structure.py", "map_records.py"):
        shutil.copy(BUILD / f, tmp_path)
    shutil.copy(SCOPES[0], tmp_path / "scope.py")
    (tmp_path / "study.yaml").write_text("dv_name: partisan animosity\nconcept_definition: dislike of the other party\n")
    paper = {"title": "A correction experiment", "year": 2022, "venue": "A journal", "doi": "10.1/x", "citations": 5, "authors": ["A. One", "B. Two"],
             "abstract": "We test whether a correction of misperceptions reduced animosity toward the other party in a survey experiment. " * 3}
    (tmp_path / "out" / "structure").mkdir(parents=True)
    (tmp_path / "out" / "gathered.json").write_text(json.dumps([paper]))
    (tmp_path / "out" / "structure" / "opencodes.json").write_text(json.dumps({"10.1/x": {
        "on_topic": 3, "kind": "empirical", "role_of_concept": "outcome", "explains": ["misperception correction"], "outcomes": ["animosity"],
        "treatment": True, "mechanism": "correction", "design": "survey experiment", "where": "United States"}}))
    (tmp_path / "out" / "structure" / "review_set.json").write_text(json.dumps([{
        "key": "10.2/r", "title": "A review", "year": 2024, "venue": "A review journal", "authors": ["C. Three"], "doi": "10.2/r",
        "citations": 9, "on_topic": 3, "why": "", "abstract": "x" * 400}]))
    (tmp_path / "driver.py").write_text(RECORDS)
    env = dict(os.environ, HOME=str(tmp_path), MAP_ENGINES="glm", SCICLOUD_API_KEY="not-a-key")
    out = subprocess.run([sys.executable, "driver.py"], cwd=tmp_path, capture_output=True, text=True, env=env, timeout=120)
    line = [x for x in out.stdout.splitlines() if x.startswith("RESULT ")]
    assert out.returncode == 0 and line, out.stderr[-1500:]
    got = json.loads(line[-1][7:])
    assert got["type"] == "meta-analysis" and got["categories"] == ["Correcting misperceptions"]      # the invented family went
    assert got["pooled"] == ["d = 0.12"] and got["dropped"] == 2                                   # 0.55 is not in its quote
    assert got["quote_found"] and got["effect_size"] == ""                                          # 9.9 is not in the abstract
    assert "direction says no effect but the finding describes one" in got["flags"] and "experiment not labelled randomized" in got["flags"]
    assert got["arms"] == ["Correction"] and got["wording"]                                         # the invented arm went
    assert got["bench"] == [["one treatment, read in the full text", "4.2 points", "scale points"],
                            ["pooled, from a synthesis", "d = 0.12", "standard deviations"]]


def test_a_quote_is_found_in_text_taken_from_a_pdf():
    """PDF text loses spaces, breaks words at line ends and puts a running head in the middle of a sentence; a real quote
    must survive that, and a changed word or number must not."""
    src = (BUILD / "map_records.py").read_text(encoding="utf-8")
    ns = {"re": re, "unicodedata": __import__("unicodedata")}
    exec(src[src.index("def squash(t):"):src.index("def numbers_in(")], ns)
    page = ("There was also a signif-\nicant penalty of$0.63(95%confidenceinterval[–.85, –.41])foropposing partisans in the trust\n"
            "[[PAGE 12]]\nIYENGAR AND WESTWOOD 701\ngame, which shows that the penalty holds in both games.")
    found = lambda q: ns["quoted"](q, page)
    assert found("a significant penalty of $0.63 (95% confidence interval [–.85, –.41]) for opposing partisans")
    assert found("for opposing partisans in the trust game, which shows that the penalty holds")
    assert not found("a significant penalty of $0.93 (95% confidence interval [–.85, –.41]) for opposing partisans")
    assert not found("a significant bonus of $0.63 for opposing partisans in the trust game")
    assert not found("penalty")
