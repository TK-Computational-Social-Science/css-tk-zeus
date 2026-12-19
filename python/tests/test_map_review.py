"""The literature component: a review from a memory map, apart from the pipeline's steps."""
import copy
import json
import re
import subprocess
import sys

import pytest

from zeus import map_review as lit

from .conftest import ROOT

EXCERPT = ROOT / "examples" / "literature_review" / "map_excerpt"
MAPS = ROOT / "memory_maps"
# The repository's map is data, not in git: `python tools/fetch_memory_map_data.py evidence`.
needs_map = pytest.mark.skipif(not (ROOT / "memory_maps" / "polarization_affect" / "evidence.json").is_file(),
                               reason="memory map missing: run python tools/fetch_memory_map_data.py evidence")
PARITY = json.loads((ROOT / "examples" / "literature_review" / "parity.json").read_text(encoding="utf-8"))
QUESTION = "Does correcting misperceptions about supporters of the other party reduce partisan animosity?"
STUDY = {"dv_name": "Affective polarization", "goal": "decrease",
         "concept_definition": "Affective polarization is the gap between how warmly people feel about supporters "
                               "of their own party and how coldly they feel about supporters of opposing parties."}


def case(name):
    return next(c for c in PARITY["cases"] if c["name"] == name)


def test_answers_match_the_file_shared_with_r():
    tool = ROOT / "tools" / "literature_parity.py"
    assert subprocess.run([sys.executable, str(tool), "--check"]).returncode == 0


def test_words_are_stemmed_the_same_everywhere():
    assert lit.tokens(PARITY["tokens"]["text"]) == PARITY["tokens"]["stems"]
    assert lit.tokens("Polarization, polarisation and POLARIZING voters") == ["polari", "polari", "polari", "voter"]
    assert lit.tokens(None) == [] and lit.tokens("the of and") == []


def test_a_question_gets_the_closest_entries_as_a_digest(tmp_path):
    rev = lit.literature_review(QUESTION, memory_map=EXCERPT, max_rows=8, out_dir=tmp_path)
    assert (rev["status"], rev["kind"], rev["covered"], rev["model"]) == ("digest", "question", "covered", None)
    assert list(rev["rows"]["ref"])[:2] == ["E75", "E184"]                 # the two misperception experiments
    assert rev["rows"]["score"].is_monotonic_decreasing
    assert rev["cited"] == sorted(rev["rows"]["ref"], key=lambda r: int(r[1:]))
    assert len(rev["references"]) == 8 and all(x.startswith("[E") for x in rev["references"])
    # every finding in the digest is a row's own finding, cited by its id
    doc = lit.load_memory_map(EXCERPT)
    by = {r["ref"]: r for r in doc["evidence"]}
    for ref in rev["cited"]:
        assert by[ref]["finding"].rstrip(".") in rev["text"] and f"[{ref}]" in rev["text"]
    assert "No model wrote this text" in rev["text"]
    for f in ("literature_review.md", "literature_rows.csv", "literature_review.json"):
        assert (tmp_path / f).stat().st_size > 0
    assert not (tmp_path / "calls.jsonl").exists()                           # no model, no call
    assert json.loads((tmp_path / "literature_review.json").read_text())["status"] == "digest"


def test_a_study_alone_gets_the_full_review_of_its_dependent_variable():
    rev = lit.literature_review(study=STUDY, memory_map=EXCERPT, max_rows=10, rows_per_claim=4)
    doc = lit.load_memory_map(EXCERPT)
    assert rev["kind"] == "depvar" and rev["status"] == "digest"
    assert list(dict.fromkeys(rev["rows"]["part"])) == ["tested"] + list(doc["claims"])
    for title in doc["claim_titles"].values():
        assert f"## {title}" in rev["text"]
    assert "## Treatments and interventions that were tested" in rev["text"]
    assert rev["rows"].groupby("part").size().drop("tested").max() <= 4
    assert "decrease Affective polarization" in rev["topic"]                 # the goal shapes the question


def test_an_idea_gets_its_own_review_with_the_model_text_checked():
    c = case("idea")
    text = ("## The predictor\nMisperceptions of the other side are common [E239].\n\n"
            "## How the predictor moves the dependent variable\nAn accurate picture lowers animosity [E184].\n\n"
            "## Experiments so far\nTwo experiments tested the correction [E184, E75].\n")
    seen = []
    rev = lit.literature_review(memory_map=EXCERPT, writer=lambda m: seen.append(m) or text, **c["args"])
    assert (rev["status"], rev["kind"]) == ("ok", "idea")
    assert rev["cited"] == ["E75", "E184", "E239"]
    assert "## Experiments so far" in rev["text"] and "Idea under review:" in rev["text"]
    user = seen[0][1]["content"]
    assert "Seeing the other side's real views" in user and "[E184]" in user and "{{" not in user
    assert set(rev["rows"].loc[rev["rows"]["cited"], "ref"]) == {"E75", "E184", "E239"}


def test_what_a_model_writes_is_checked_against_the_map():
    c = case("written")
    rev = lit.literature_review(memory_map=EXCERPT, writer=lambda m: c["model_text"], **c["args"])
    ch = rev["checks"]
    assert rev["status"] == "ok" and rev["cited"] == ["E75", "E184", "E234", "E239"]
    body = rev["text"].split("## References")[0]
    assert ch["unknown_citations"] == ["E999"] and "E999" not in body               # an invented id is taken out
    assert ch["unsupported_numbers"] == ["41"]                                     # 6.66 and 35 are in the entries
    assert len(ch["uncited_paragraphs"]) == 1 and ch["dropped_reference_list"]
    assert "A made-up reference" not in rev["text"]                                # the list comes from the map
    assert rev["text"].count("- [E") == 4 and "(E184)" not in rev["text"]


def test_an_answer_that_cites_nothing_is_not_used():
    rev = lit.literature_review(QUESTION, memory_map=EXCERPT, writer=lambda m: "A fluent review with no ids.")
    assert rev["status"] == "digest_fallback" and rev["model"] is None
    assert rev["checks"]["parts_fallback"] == ["question"] and "could not be used" in rev["text"]
    assert "A fluent review" not in rev["text"]


def test_a_model_is_called_and_logged_the_zeus_way(tmp_path, models_path):
    # the offline mock model answers "mock", which cites nothing: the digest is returned, the call is logged
    rev = lit.literature_review(QUESTION, memory_map=EXCERPT, model="mock-a", models=models_path, out_dir=tmp_path)
    assert rev["status"] == "digest_fallback"
    calls = [json.loads(x) for x in (tmp_path / "calls.jsonl").read_text().splitlines()]
    assert len(calls) == 1 and calls[0]["stage"] == "literature_review" and calls[0]["status"] == "ok"
    with pytest.raises(KeyError):
        lit.literature_review(QUESTION, memory_map=EXCERPT, model="no-such-model", models=models_path)


def test_a_topic_the_map_does_not_cover_gets_no_review():
    rev = lit.literature_review("How do carbon taxes affect household energy consumption?", memory_map=EXCERPT,
                                writer=lambda m: pytest.fail("no model call for a topic that is not covered"))
    assert rev["status"] == "not_covered" and rev["covered"] == "not covered" and rev["cited"] == []
    assert "does not cover this topic" in rev["text"] and "## References" not in rev["text"]
    with pytest.raises(ValueError):
        lit.literature_review(memory_map=EXCERPT)


def test_the_map_that_covers_the_topic_is_chosen(tmp_path):
    other = copy.deepcopy(lit.load_memory_map(EXCERPT))
    other["domain"] = "something else"
    for r in other["evidence"]:
        for k in ("title", "finding", "mechanism", "measures", "effect", "limitation_or_gap", "data", "quote"):
            r[k] = "Carbon taxes lowered household energy consumption."
    for name, doc in (("a_energy", other), ("b_polarization", lit.load_memory_map(EXCERPT))):
        (tmp_path / name).mkdir()
        (tmp_path / name / "evidence.json").write_text(json.dumps(doc), encoding="utf-8")
    rev = lit.literature_review(QUESTION, memory_map=tmp_path)
    assert rev["map"] == "b_polarization" and set(rev["checks"]["maps_compared"]) == {"a_energy", "b_polarization"}
    rev = lit.literature_review("Do carbon taxes lower household energy consumption?", memory_map=tmp_path)
    assert rev["map"] == "a_energy"
    assert list(lit.list_memory_maps(tmp_path)["name"]) == ["a_energy", "b_polarization"]


def test_a_broken_map_is_refused(tmp_path):
    doc = lit.load_memory_map(EXCERPT)
    assert lit.check_memory_map(doc) == []
    bad = copy.deepcopy(doc)
    bad["evidence"][0]["claims"] = ["C99"]
    bad["evidence"][1]["ref"] = bad["evidence"][2]["ref"]
    bad["evidence"][3]["finding"] = ""
    bad["evidence"][4]["role"] = "proves"
    problems = " ".join(lit.check_memory_map(bad))
    for word in ("C99", "used twice", "no finding", "role must be"):
        assert word in problems
    (tmp_path / "evidence.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        lit.load_memory_map(tmp_path)
    with pytest.raises(FileNotFoundError):
        lit.load_memory_map(tmp_path / "nothing_here")


@needs_map
def test_the_maps_in_the_repository_can_be_used():
    maps = lit.list_memory_maps(MAPS)
    assert len(maps) >= 1
    for path in maps["path"]:
        doc = lit.load_memory_map(path)                                               # raises if a row is broken
        assert doc.get("domain") and doc.get("claims")
        assert set(doc.get("claim_titles") or {}) == set(doc["claims"])


@needs_map
def test_the_example_studies_load_and_are_reviewed_from_the_map_that_covers_them():
    import zeus
    own = {"affective_polarization": "polarization_affect"}
    for name, its_map in own.items():
        f = ROOT / "examples" / name / "study.yaml"
        assert zeus.load_study(f)["study_id"] == name
        rev = lit.literature_review(study=f, memory_map=MAPS)
        assert (rev["map"], rev["kind"], rev["covered"], rev["status"]) == (its_map, "depvar", "covered", "digest"), name
        heads = re.findall(r"(?m)^## (.+)$", rev["text"])                        # the treatments are reviewed once
        assert heads[0] == "Treatments and interventions that were tested" and len(heads) == len(set(heads))
        assert sum(h.lower().startswith("treatment") for h in heads) == 1, heads
        for other in set(own.values()) - {its_map}:                             # and no other map passes for it
            alone = lit.literature_review(study=f, memory_map=MAPS / other)
            assert alone["status"] == "not_covered" and alone["cited"] == [], (name, other)
    phones = lit.literature_review(study=ROOT / "examples" / "phoneless_schools" / "study.yaml", memory_map=MAPS)
    assert phones["status"] == "not_covered" and "does not cover this topic" in phones["text"]
    idea = "Tell respondents how much is spent per pupil in their district before asking about school taxes."
    rev = lit.literature_review(study=ROOT / "examples" / "affective_polarization" / "study.yaml", idea=idea,
                                memory_map=MAPS)
    assert (rev["map"], rev["kind"]) == ("polarization_affect", "idea")       # the study decides the map, not the idea


@needs_map
def test_command_line(capsys):
    assert lit.main([QUESTION, "--map", str(EXCERPT), "--rows", "5"]) == 0
    out = capsys.readouterr()
    assert out.out.startswith("# Literature review: Does correcting") and "[digest; question review" in out.err
    assert lit.main(["--list", "--map", str(MAPS)]) == 0
    assert "polarization_affect" in capsys.readouterr().out


def test_no_step_of_the_pipeline_uses_the_component():
    """The literature review and the memory map are separate modules: nothing in the pipeline
    imports, calls or mentions them, and no step prompt is fed from a map. One opt-in exception (19 Dec, the
    lit-review diagram of Gena and Levi): zeus-run's python literature backend writes the papers it reviewed into a
    memory map when `literature_memory_map` is set; it never reads a map into a prompt, and the default sets none."""
    separate = ("map_review", "memory_map", "map_search", "idea_evidence",     # idea_evidence is called only by run_zeus(memory_map=), on Gena_branch
                "idea_grader")      # reads a map only when grade_ideas(memory_map=) is given; run_zeus passes none
    opt_in = {"literature": "memory_map", "unified": "literature_memory_map"}   # the only words these two may use
    word = re.compile("map_review|memory_map|memory.map|map_search|find_evidence|which_map", re.I)
    for f in sorted((ROOT / "python" / "src" / "zeus").glob("*.py")) + sorted((ROOT / "r" / "R").glob("*.R")):
        if f.stem in separate:
            continue
        text = f.read_text(encoding="utf-8")
        if f.stem in opt_in:
            text = re.sub(rf"\b{opt_in[f.stem]}\b|\bself\.memory_map\b|memory_map=", "", text)
            text = re.sub(r"MemoryWiki|memory map when|into a memory map", "", text)
        assert not word.search(text), f"{f.relative_to(ROOT)} mentions a separate module: {word.search(text)}"
    from zeus.unified import DEFAULTS
    assert "literature_memory_map" not in DEFAULTS
    for f in sorted((ROOT / "prompts").glob("*.txt")):                         # no step prompt is fed from a map
        if not f.name.startswith("literature_"):
            text = f.read_text(encoding="utf-8")
            assert not re.search(r"memory.map|\{\{(evidence|claims|map_name)\}\}", text, re.I), f.name
