"""Offline checks of the Python port of Levente's literature-review workflow (zeus.litreview).

Port of tests/test_offline.R of levente/lit-review-v2 (99bbf9a): unit checks of the pieces that broke
before, and complete runs with mock model answers (LLM_MOCK=1), no network (OFFLINE=1) and made-up
saved searches.
"""
import json
import re

import numpy as np
import pandas as pd
import pytest

from zeus.litreview import cache, clustering, codebook as CB, llm, s2, studies as S


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_MOCK", "1")
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("FAST_BUDGET_MIN", "30")
    s2.FOLDER = str(tmp_path)
    llm.setup(tmp_path)
    yield


# ---------------------------------------------------------------- 1. unit checks
def test_clustering_groups_similar_labels():
    lab = ["exposure to partisan media", "partisan media use", "partisan news exposure", "cross-party contact",
           "interparty contact", "positive cross-party contact", "economic inequality", "income inequality"]
    cl = clustering.cluster_texts(lab, per_cluster=3)
    assert len(cl["cluster"]) == len(lab) and cl["cluster"][0] == cl["cluster"][1] and cl["cluster"][3] == cl["cluster"][4]
    assert clustering.tfidf_vectors(["the party's voters", "voter age", "contact"]).shape[0] == 3


def test_mock_answers_echo_ids():
    sch = llm.obj_schema(dict(papers=dict(type="array", items=llm.obj_schema(dict(paperId=dict(type="string"),
                                                                                    role=dict(type="string", enum=["outcome", "other"]))))))
    m = llm.llm_json("paperId: P1\nx\npaperId: P2\ny", sch)
    assert [p["paperId"] for p in m["papers"]] == ["P1", "P2"]


def test_names_and_shorter_names():
    assert all(S.has_name(["Affective Polarisation in Europe", "outparty animosity", "out\u2013party animosity"],
                          ["affective polarization", "out-party animosity"]))
    assert not S.has_name("polarization of light", ["affective polarization"])
    assert S.shorter_names(["affective political polarization", "party animosity"]) == ["political polarization", "affective polarization", "affective political"]


def test_dedupe_types_shares():
    ab = ("participants either reduced their exposure to online political articles during several weeks or greatly increased "
          "consumption while surveys measured knowledge attitudes wellbeing partisan feelings across three different countries")
    d = pd.DataFrame(dict(paperId=list("abcd"), title=["Null effects of news exposure", "Correction: Null effects of news exposure",
                                                       "A causal test of a news vacation", "Something else entirely"],
                          abstract=[ab, ab, ab, "Short unrelated text about voting rules"],
                          doi=["10.1057/x", "10.1057/y", "10.21203/rs.3.rs-1/v1", "10.1/z"], venue="", citations=[5, 9, 50, 1]))
    u = S.dedupe_studies(d)
    assert list(u["paperId"]) == ["a", "d"] and u["n_versions"].iloc[0] == 3
    ty = S.study_type(["A systematic review of media effects", "Survey experiment on contact", "Trends in Europe", "An overview of my data"],
                      ["", "We randomized", "Panel data. The manuscript passed peer review.", ""])
    assert list(ty) == ["review", "experiment", "other", "review"]
    pk = S.pick_by_shares(pd.DataFrame(dict(paperId=[str(i) for i in range(1, 101)], citations=list(range(100, 0, -1)))),
                          ["experiment"] * 90 + ["other"] * 10, 20, dict(review=.2, experiment=.4, other=.4))
    assert len(pk) == 20 and sum(int(p) > 90 for p in pk["paperId"]) == 8


def test_coding_checks():
    al = dict(role=["outcome", "not_about_concept"], design=["survey experiment", "unclear"], evidence=["causal: randomized", "unclear"],
              result=["increases", "null", "not reported"])
    ex = lambda lab, res="increases", fin="More hostility": dict(predictor=lab, predictor_as_studied="x", finding=fin, evidence="unclear", result=res)  # noqa: E731
    pc = dict(role="outcome", design="unclear", explanations=[ex("correlational"), ex("partisan media use"), ex("family ties", "null", "Tested; abstract reports no results")])
    assert len(S.coding_problems(pc, al)) == 2
    cc = S.clean_coding(pc, al)
    assert len(cc["explanations"]) == 2 and cc["explanations"][1]["result"] == "not reported" and not S.coding_problems(cc, al)
    bad1 = dict(role="outcome", design=al["design"][0], explanations=[{"finding": "f", "predictor": "overtime hours", "evidence": al["evidence"][0],
                                                                      "result": al["result"][0], "predictor_as_studied extra": "Hours of overtime per week"}])
    assert any("has no predictor_as_studied" in p for p in S.coding_problems(bad1, al))
    assert S.clean_coding(bad1, al)["explanations"][0]["predictor_as_studied"] == "Hours of overtime per week"


def test_codebook_rules():
    pr = lambda n: CB.codebook_problems(pd.DataFrame(dict(family="f", name=n, definition="A definition that is long enough.", excludes="")), ["employee burnout"])  # noqa: E731
    assert all(pr(["drivers of employee burnout", "attempts to reduce stress", "other factors", "work conditions"]))
    assert not any(pr(["weekly working hours", "supervisor support", "perceived job insecurity", "sleep quality"]))
    rng = np.random.default_rng(1)
    wd = [f"w{i}" for i in range(1, 61)]
    many = [" ".join(rng.choice(wd, 3, replace=False)) for _ in range(400)]
    many = [re.sub("([0-9])", lambda m: "x" + "abcdefghij"[int(m.group(1))], t) for t in many]
    tg = CB.tight_groups(many, max_groups=50)
    assert max(tg["group"]) == 50 and pd.Series(tg["group"]).value_counts().max() < 60 and tg["show"] == 8


def _fake_book():
    place = dict(C1="hours|overtime|rest", C2="boss|manager", C3="noise")
    calls = [0]

    def e(n, d):
        return dict(definition=d, excludes="", name=n)

    def fam(*xs):
        return dict(families=[dict(family=f, explanations=[x]) for f, x in zip(["workload", "support", "place"], xs)])

    def fake(prompt, schema, system, effort):
        calls[0] += 1
        if "Unclear explanations" in prompt:
            return dict(families=[])
        if "families" in schema["properties"]:
            if "first version" in prompt:
                return fam(e("working hours", "Time spent at work each week"), e("supervisor support", "Help given by the direct manager"),
                           e("office noise", "Sound level where people work"))
            return fam(e("drivers of employee burnout", "Anything that matters for it"), e("supervisor support", "Help given by the direct manager"),
                       e("office noise", "Sound level where people work"))
        lines = re.findall(r"(?m)^[0-9]+\. .*$", prompt)
        code = [next((k for k, rx in place.items() if re.search(rx, l)), "none") for l in lines]
        if "noise a" in prompt and "[support]" not in prompt:
            code = ["C2" if "noise" in l else c for l, c in zip(lines, code)]
        return dict(sorted=[dict(no=int(l.split(".")[0]), code=c, reversed="lack of" in l) for l, c in zip(lines, code)])
    return fake, calls


def test_build_clusters_with_a_stand_in_model(tmp_path):
    it = pd.DataFrame(dict(label=["long hours", "overtime", "lack of rest", "boss support", "manager backing", "shoe size", "noise a", "noise b", "noise c"]))
    it["text"] = it["label"] + ": x"
    fake, calls = _fake_book()
    b = CB.build_clusters(it, "employee burnout", "Exhaustion from work.", ["employee burnout"], fake, tmp_path)
    where = {a["label"]: a["cluster"] for a in b["assignments"]}
    assert [c["name"] for c in b["clusters"]] == ["working hours", "supervisor support"] and where["overtime"] == "working hours"
    assert where["shoe size"] == CB.NO_FIT and b["assignments"][2]["polarity"] == "reversed"
    assert where["noise a"] == CB.NO_FIT and b["quality"]["dissolved"] == 1
    n1 = calls[0]
    CB.build_clusters(it, "employee burnout", "Exhaustion from work.", ["employee burnout"], fake, tmp_path)
    assert calls[0] == n1, "a rerun asks the model nothing again"


def test_add_missing_and_drop_single():
    lo = pd.DataFrame(dict(label=["women", "female staff", "female sex", "night work", "odd a", "odd b"]))
    lo["text"] = lo["label"] + ": x"
    cb0 = pd.DataFrame(dict(code=["C1"], family=["workload"], name=["night work"], definition=["Work done during the night"], excludes=[""]))

    def add_fake(prompt, schema, system, effort):
        if "families" in schema["properties"]:
            return dict(families=[dict(family="people", explanations=[dict(definition="Being a woman rather than a man", excludes="", name="female sex")]),
                                  dict(family="rest", explanations=[dict(definition="Anything that is left over", excludes="", name="other factors")])])
        lines = re.findall(r"(?m)^[0-9]+\. .*$", prompt)
        return dict(sorted=[dict(no=int(l.split(".")[0]), code="A1" if re.search("wom|fem", l) else "none", reversed=False) for l in lines])
    s0 = pd.DataFrame(dict(no=range(1, 7), code=["", "", "", "C1", "", ""], reversed=False, missing=False))
    am = CB.add_missing(lo, s0, cb0, "employee burnout", ["employee burnout"], add_fake, None, None)
    assert am["added"] == 1 and list(am["s"]["code"]) == ["A1", "A1", "A1", "C1", "", ""] and list(am["cb"]["name"]) == ["night work", "female sex"]
    st = lo.assign(studies=[["p1"], ["p2"], ["p3"], ["p4"], ["p5"], ["p5"]])
    cb = pd.concat([am["cb"], pd.DataFrame(dict(code=["C2"], family=["f"], name=["odd"], definition=["Odd things at work"], excludes=[""]))], ignore_index=True)
    ds = CB.drop_single(st, pd.DataFrame(dict(no=range(1, 7), code=["A1", "A1", "A1", "C1", "C2", "C2"], reversed=False, missing=False)), cb, add_fake, None, None)
    assert list(ds["cb"]["name"]) == ["female sex"] and ds["dropped"] == 2 and list(ds["s"]["code"]) == ["A1", "A1", "A1", "", "", ""]


def test_search_cache(tmp_path):
    d = tmp_path / "c"
    cached = cache.search_cache(d, dict(names="a"))
    n = [0]

    def search(x):
        n[0] += 1
        return x
    r1 = cached("down", lambda: search(pd.DataFrame()), complete=lambda: False)
    r2 = cached("down", lambda: search(pd.DataFrame(dict(paperId=["p"]))))
    r3 = cached("down", lambda: search(pd.DataFrame(dict(paperId=["q"]))))
    assert len(r1) == 0 and r2["paperId"].iloc[0] == "p" and r3["paperId"].iloc[0] == "p" and n[0] == 2
    r4 = cache.search_cache(d, dict(names="a"))("down", lambda: pd.DataFrame(dict(paperId=["z"])))
    r5 = cache.search_cache(d, dict(names="b"))("down", lambda: pd.DataFrame(dict(paperId=["new"])))
    assert r4["paperId"].iloc[0] == "p" and r5["paperId"].iloc[0] == "new"


def test_fix_field_names():
    sch = llm.obj_schema(dict(main_text=dict(type="string"), papers=dict(type="array", items=llm.obj_schema(dict(
        paperId=dict(type="string"), effects=dict(type="array", items=llm.obj_schema(dict(as_studied=dict(type="string"), result=dict(type="string")))))))))
    fx = llm.fix_field_names(json.loads('{"maintext":"a","papers":[{"paperId":"1","effects":[{"As studied":"x","result":"y"}]},{"paperId":"2","effects":[]}]}'), sch)
    assert fx["main_text"] == "a" and fx["papers"][0]["effects"][0]["as_studied"] == "x"
