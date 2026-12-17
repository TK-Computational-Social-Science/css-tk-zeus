import json
import warnings

import numpy as np
import pytest

from zeus import map_search as S


def test_search_joins_meaning_and_words(tmp_path):
    d = tmp_path / "index"
    d.mkdir()
    rows = [{"kind": k, "id": i, "cite": "", "doi": "", "text": t} for k, i, t in [
        ("study", "E1", "talking with opponents"), ("study", "E2", "television news"), ("idea", "I1", "talking robots")]]
    (d / "entries.json").write_text(json.dumps({"entries": rows}))
    (tmp_path / "evidence.json").write_text(json.dumps({"evidence": []}))
    np.save(d / "vectors.npy", np.array([[1, 0], [0, 1], [.9, .1]], dtype=np.float16))
    hits = S.search(tmp_path, "talking", n=2, kinds=["study"], vector=[1, 0])
    assert [h["id"] for h in hits] == ["E1", "E2"]
    assert S.search(tmp_path, "talking", n=1, kinds=["idea"], vector=[1, 0])[0]["id"] == "I1"


def test_search_says_when_its_index_is_older_than_the_map(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "embed", lambda texts, **k: np.array([[1, 0]] * len(texts), dtype=np.float32))
    row = {"ref": "E1", "title": "Letters", "finding": "Letters help.", "mechanism": "letters"}
    (tmp_path / "evidence.json").write_text(json.dumps({"evidence": [row]}))
    S.build_index(tmp_path)
    with warnings.catch_warnings():
        warnings.simplefilter("error")                       # nothing to say: the index is as new as the map
        assert S.search(tmp_path, "letters", vector=[1, 0])[0]["id"] == "E1"
    (tmp_path / "added.jsonl").write_text(json.dumps({**row, "ref": "E2", "title": "Calls", "finding": "Calls help."}) + "\n")
    S.LOOKED.clear()
    with pytest.warns(UserWarning, match="1 entries of .* are not in its search index"):
        S.search(tmp_path, "letters", vector=[1, 0])
    assert S.missing(tmp_path) == 1 and S.build_index(tmp_path) == 2 and S.missing(tmp_path) == 0
