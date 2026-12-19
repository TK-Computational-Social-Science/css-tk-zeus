"""The map's categories from the workflow's codebook (tools/map_build/codebook_cards.py): cards, the findings and records filed under them, the old ones kept. No model."""
import csv
import json
import subprocess
import sys

import yaml

from .conftest import ROOT


def table(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)


def test_the_codebook_becomes_the_cards(tmp_path):
    m = tmp_path / "map"; here = m / "workflow" / "step1_concept"; here.mkdir(parents=True)      # the old name: renamed by the script
    (here / "predictor_clusters.json").write_text(json.dumps({"generated": {"clusters": [
        {"family": "talk", "name": "deliberative discussion", "description": "structured talk", "excludes": "chats", "agreement": 0.9},
        {"family": "identity", "name": "social group identification", "description": "attachment to a group", "excludes": "", "agreement": 0.8},
        {"family": "x", "name": "ungrouped", "description": "", "excludes": ""}]}}))
    n = lambda **k: {"cluster": "", "studies": 0, "r_studies": 0, "r_inc": 0, "r_dec": 0, "r_nul": 0, "r_mix": 0, "verdict": "mixed", "verdict_causal": "mixed", **k}   # noqa: E731
    table(here / "explanation_clusters.csv", [n(cluster="deliberative discussion", studies=2, r_studies=9, verdict="confident: decreases"),       # r_ counts correlational studies: not used
                                              n(cluster="social group identification", studies=3, r_studies=3), n(cluster="ungrouped", studies=9)])
    f = lambda key, doi, c, ev="causal: randomized", flag="": {"key": key, "doi": doi, "cluster": c, "evidence": ev, "predictor_as_studied": f"{c} as in {key}", "flag": flag, "cluster_result": "decreases"}   # noqa: E731
    table(here / "explanation_findings.csv", [f("E1", "10.1/1", "deliberative discussion"), f("E2", "10.1/2", "deliberative discussion"), f("E2", "10.1/2", "social group identification", "correlational"),
                                              f("E3", "", "social group identification", "causal: quasi-experimental"), f("E4", "10.1/4", "ungrouped"), f("E5", "10.1/5", "deliberative discussion", flag="quote not found")])
    (m / "cards.yaml").write_text(yaml.safe_dump({"cards": [{"id": "T01", "display_name": "From a review"}]}))
    (m / "evidence.json").write_text(json.dumps({"evidence": [{"ref": f"E{i}", "doi": f"10.1/{i}", "claims": ["T01"]} for i in range(1, 6)]}))
    table(m / "findings.csv", [{"paperId": "a", "doi": "10.1/2", "cards": "T01", "key_finding": "x"}, {"paperId": "b", "doi": "10.1/9", "cards": "T01", "key_finding": "y"}])
    for _ in range(2):                                                         # a second run keeps the first copy of the old categories
        got = subprocess.run([sys.executable, str(ROOT / "tools" / "map_build" / "codebook_cards.py"), str(m), str(tmp_path / "old")], capture_output=True, text=True)
        assert got.returncode == 0, got.stderr
    C = yaml.safe_load((m / "cards.yaml").read_text())["cards"]
    assert [(c["id"], c["display_name"], c["side"], c["n_papers"]) for c in C] == [("K01", "Social group identification", "causes", 3), ("K02", "Deliberative discussion", "treatments", 2)]
    assert C[1]["n_randomized"] == 2 and C[0]["n_randomized"] == 0 and C[1]["directions_randomized"]["reduces outcome"] == 2 and C[1]["exclude"] == "chats" and C[1]["positives"] == ["deliberative discussion as in E1", "deliberative discussion as in E2"]
    claims = {e["ref"]: e["claims"] for e in json.loads((m / "evidence.json").read_text())["evidence"]}
    assert claims == {"E1": ["K02"], "E2": ["K01", "K02"], "E3": ["K01"], "E4": [], "E5": []}        # an unfit predictor and a flagged finding file nothing
    assert [r["cards"] for r in csv.DictReader(open(m / "findings.csv"))] == ["K01;K02", ""]
    assert yaml.safe_load((tmp_path / "old" / "cards.yaml").read_text())["cards"][0]["id"] == "T01" and (tmp_path / "old" / "README.md").exists()


def test_a_workflow_folder_of_the_old_name_is_renamed_once(tmp_path):
    sys.path.insert(0, str(ROOT / "tools" / "map_build"))
    import workflow_dirs as WD
    (tmp_path / "workflow" / "step1_concept").mkdir(parents=True); (tmp_path / "workflow" / "step1_concept" / "result.json").write_text("{}")
    assert WD.folder(tmp_path) == tmp_path / "workflow" / "outcome" and (tmp_path / "workflow" / "outcome" / "result.json").exists()
    (tmp_path / "workflow" / "steps34_predictor").mkdir()
    assert WD.folder(tmp_path, WD.PREDICTOR) == tmp_path / "workflow" / "predictor" and not (tmp_path / "workflow" / "steps34_predictor").exists()
    (tmp_path / "workflow" / "step3_link").mkdir(); (tmp_path / "workflow" / "link").mkdir()
    assert WD.folder(tmp_path, WD.STEP5).exists() and (tmp_path / "workflow" / "step3_link").exists()        # both there: nothing is moved
