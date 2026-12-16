import json

import numpy as np

from zeus import map_search as S


def test_search_joins_meaning_and_words(tmp_path):
    d = tmp_path / "index"
    d.mkdir()
    rows = [{"kind": k, "id": i, "cite": "", "doi": "", "text": t} for k, i, t in [
        ("study", "E1", "talking with opponents"), ("study", "E2", "television news"), ("idea", "I1", "talking robots")]]
    (d / "entries.json").write_text(json.dumps({"entries": rows}))
    np.save(d / "vectors.npy", np.array([[1, 0], [0, 1], [.9, .1]], dtype=np.float16))
    hits = S.search(tmp_path, "talking", n=2, kinds=["study"], vector=[1, 0])
    assert [h["id"] for h in hits] == ["E1", "E2"]
    assert S.search(tmp_path, "talking", n=1, kinds=["idea"], vector=[1, 0])[0]["id"] == "I1"
