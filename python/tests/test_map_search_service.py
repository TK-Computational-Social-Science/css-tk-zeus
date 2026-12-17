"""The map behind the address of Semantic Scholar (tools/map_build/search_service.py). A made-up Semantic Scholar, no network."""
import json
import sys
import threading

import requests

from .conftest import ROOT

sys.path.insert(0, str(ROOT / "tools" / "map_build"))
import search_service as S  # noqa: E402


def paper(n, title, abstract="", cites=1):
    return {"paperId": f"{n:040x}", "corpusId": n, "title": title, "abstract": abstract, "citationCount": cites, "externalIds": {"DOI": f"10.1/{n}"}, "authors": [{"name": "Ann One"}], "year": 2020}


class Outside:
    def __init__(self):
        self.calls = []

    def request(self, how, url, params=None, json=None, headers=None, timeout=0):
        self.calls.append(url); rows = [paper(1, "Affective polarisation in Europe", "We measure it.", 5), paper(2, "Partisan animosity", "An experiment reduces it.", 9)]

        class R:
            status_code = 200

            def json(_):
                return [next((p for p in rows if i in (p["paperId"], f"DOI:10.1/{p['corpusId']}")), None) for i in json_ids] if url.endswith("batch") else {"data": rows, "recommendedPapers": rows}
        json_ids = (json or {}).get("ids", [])
        return R()


def test_the_search_language():
    q = S.matcher('("affective polarization" | "partisan animosity") + (reduc* | scale) -tourism')
    assert q("Affective polarisation: how to reduce it") and q("A scale of partisan  animosity") and not q("Partisan animosity") and not q("Reducing partisan animosity in tourism") and not q("Polarization of light is reduced")


def test_the_map_answers_like_the_real_service_and_asks_outside_only_once(tmp_path):
    (tmp_path / "map").mkdir(); (tmp_path / "map" / "evidence.json").write_text(json.dumps({"evidence": [{"ref": "E7", "doi": "10.1/2"}]}))
    out = Outside(); pool = S.Pool(tmp_path / "map", tmp_path / "cache", session=out); pool.keep([paper(3, "More on partisan animosity", cites=7)], "map")
    web = S.serve(pool, 0); threading.Thread(target=web.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{web.server_port}"
    get = lambda: requests.get(at + "/graph/v1/paper/search/bulk", params={"query": '"partisan animosity"'}, timeout=20).json()                     # noqa: E731
    a = get(); assert [p["corpusId"] for p in a["data"]] == [2, 3, 1] and a["total"] == 3 and a["token"] is None                                      # the map's own paper is in, the most cited first
    assert get() == a and len(out.calls) == 1
    b = requests.post(at + "/graph/v1/paper/batch", json={"ids": ["DOI:10.1/1", f"{3:040x}", "CorpusId:2"]}, timeout=20).json(); assert [p["corpusId"] for p in b] == [1, 3, 2] and len(out.calls) == 1
    assert len(requests.post(at + "/recommendations/v1/papers", json={"positivePaperIds": ["x"]}, timeout=20).json()["recommendedPapers"]) == 2
    web.shutdown(); rows = (tmp_path / "map" / "pool.csv").read_text(); assert f"{2:040x},E7," in rows and "An experiment" not in rows                # the link to the map is published, abstracts are not
    again = S.Pool(tmp_path / "map", tmp_path / "cache", offline=True, session=None); assert len(again.bulk('"partisan animosity"')) == 3 and again.ranked("partisan animosity", 5)


def test_private_abstracts_are_searched_when_they_are_there(tmp_path, monkeypatch):
    import numpy as np
    from zeus import map_search as M

    def embed(texts, batch=24):
        X = np.zeros((len(texts), 512)) + 1e-6
        for i, t in enumerate(texts):
            for w in t.lower().replace(".", "").split():
                X[i, sum(ord(c) * (n + 1) for n, c in enumerate(w)) % 512] += 1
        return (X / np.linalg.norm(X, axis=1, keepdims=True)).astype(np.float32)
    monkeypatch.setattr(M, "embed", embed); row = lambda n, t: {"ref": f"E{n}", "title": t, "finding": "It lowered hostility.", "doi": f"10.1/{n}", "short": "One"}             # noqa: E731
    (tmp_path / "evidence.json").write_text(json.dumps({"evidence": [row(1, "A study"), row(2, "Another study"), row(3, "Third study")]}))
    M.build_index(tmp_path); (tmp_path / "private").mkdir(); (tmp_path / "private" / "abstracts.json").write_text(json.dumps({"10.1/3": "People watched leaders embrace on television."}))
    M.build_index(tmp_path); got = M.search(tmp_path, "leaders embrace on television", 3); assert got[0]["id"] == "E3" and "television" not in (tmp_path / "index" / "entries.json").read_text()
