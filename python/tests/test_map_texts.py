"""Full texts and PDFs of a map (tools/map_build/texts.py): listed in git, kept out of git. Made-up files, no network."""
import csv
import hashlib
import importlib.util
import json
import subprocess

from .conftest import ROOT


def load():
    s = importlib.util.spec_from_file_location("map_texts", ROOT / "tools" / "map_build" / "texts.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def work_folder(d):
    """a work folder as the map tools leave it: fetched texts, the open ones pooled, PDFs downloaded and fetched by hand"""
    for f in ("texts_extra", "more_texts", "pool_texts", "pdfs", "pdfs_user", "cache"):
        (d / f).mkdir(parents=True)
    (d / "texts_extra" / "aaa.txt").write_text("An open paper, as first fetched.", encoding="utf-8")
    (d / "texts_extra" / "bbb.txt").write_text("A paper that came through a subscription key.", encoding="utf-8")
    (d / "texts_extra" / "index.json").write_text(json.dumps({"10.1/OPEN": {"file": "aaa.txt", "source": "open copy", "title": "Open  paper"},
                                                              "10.1/key": {"file": "bbb.txt", "source": "elsevier", "title": "Key paper"},
                                                              "10.1/gone": {"file": "zzz.txt", "source": "open copy", "title": "Its file is gone"}}), encoding="utf-8")
    (d / "more_texts" / "index.json").write_text("{}", encoding="utf-8")
    (d / "pool_texts" / "P1.txt").write_text("# source: open copy\nAn open paper, as first fetched.", encoding="utf-8")
    with (d / "pool_texts" / "INDEX.csv").open("w", encoding="utf-8", newline="") as h:
        csv.writer(h).writerows([["paperId", "doi", "source", "characters"], ["P1", "10.1/open", "open copy", 32]])
    url = "https://example.org/open.pdf"; name = hashlib.sha1(url.encode()).hexdigest()[:16] + ".pdf"
    (d / "pdfs" / name).write_bytes(b"%PDF open"); (d / "pdfs" / "0000000000000000.pdf").write_bytes(b"%PDF nobody knows whose")
    (d / "cache" / "rows.json").write_text(json.dumps({"rows": [{"doi": "https://doi.org/10.1/OPEN", "display_name": "Open paper", "best_oa_location": {"pdf_url": url}}]}), encoding="utf-8")
    (d / "cache" / "z_later.json").write_text(json.dumps({"pdf_url": url}), encoding="utf-8")      # a table that has the address but not the paper
    (d / "pdfs_user" / "10.1_hand.pdf").write_bytes(b"%PDF by hand")
    (d / "user_pdfs.json").write_text(json.dumps([{"doi": "10.1/hand", "title": "By hand", "file": "10.1_hand.pdf"}]), encoding="utf-8")
    return name


def test_the_list_names_every_text_and_pdf_and_pull_checks_what_it_copies(tmp_path):
    T = load(); work, m = tmp_path / "work", tmp_path / "map"; m.mkdir(); name = work_folder(work)
    (m / "evidence.json").write_text(json.dumps({"evidence": [{"ref": "E1", "doi": "10.1/open"}, {"ref": "E2", "doi": "10.1/none"}]}), encoding="utf-8")
    (m / "added.jsonl").write_text(json.dumps({"ref": "A1", "doi": "10.1/KEY"}) + "\n", encoding="utf-8")
    assert T.main(["register", str(m), str(work)]) == 0
    r = {x["doi"] or x["pdf_file"]: x for x in T.listed(m)}
    assert set(r) == {"10.1/open", "10.1/key", "10.1/hand", "pdfs/0000000000000000.pdf"}                 # a text whose file is gone is not listed; a PDF of no known paper is
    o = r["10.1/open"]; assert (o["paperId"], o["shared"], o["text_file"], o["pdf_file"], o["title"]) == ("P1", "yes", "fulltext/P1.txt", f"pdfs/{name}", "Open paper")
    assert (r["10.1/key"]["shared"], r["10.1/key"]["text_file"], r["10.1/key"]["source"]) == ("no", "texts_extra/bbb.txt", "elsevier")
    assert (r["10.1/hand"]["text_file"], r["10.1/hand"]["pdf_file"], r["10.1/hand"]["shared"]) == ("", "pdfs_user/10.1_hand.pdf", "no")
    assert max(len(v) for x in r.values() for v in x.values()) < 200                                      # the list carries no text
    s = T.status(m)
    assert (s["texts"], s["texts that may be passed on"], s["texts in the private store only"], s["of them through a subscription key or by hand"], s["PDFs"], s["PDFs not tied to a paper"]) == (2, 1, 1, 1, 3, 1)
    assert (s["studies of the map"], s["of them with a text"], s["texts on this machine"]) == (3, 2, 0) and T.text(m, "10.1/open") is None
    shared = tmp_path / "shared"; (shared / "fulltext").mkdir(parents=True)                                # the shared store has the open texts only
    (shared / "fulltext" / "P1.txt").write_bytes((work / "pool_texts" / "P1.txt").read_bytes())
    assert T.pull(m, shared) == (1, 0, 1, 0) and T.text(m, "10.1/OPEN").startswith("# source: open copy")
    assert T.pull(m, work, pdf=True) == (4, 1, 0, 0) and (m / "private" / "texts" / "pdfs_user" / "10.1_hand.pdf").is_file()      # a work folder is a store too
    (m / "private" / "texts" / "texts_extra" / "bbb.txt").write_text("cut short", encoding="utf-8")
    assert T.status(m)["of them changed since they were listed"] == 1
    (work / "texts_extra" / "bbb.txt").write_text("another file under the old name", encoding="utf-8")
    assert T.pull(m, work) == (0, 1, 0, 1) and not (m / "private" / "texts" / "texts_extra" / "bbb.txt").exists()                # not the listed file: it does not stay


def test_no_paper_text_or_pdf_is_in_git():
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    assert tracked, "git lists no files"
    ours = lambda f: f.endswith("/literature_review.pdf") and "/reviews/" in f      # noqa: E731  a review this project wrote, not a paper
    assert [f for f in tracked if f.lower().endswith(".pdf") and not ours(f)] == []
    assert [f for f in tracked if "/private/" in f or re_store(f)] == []
    ignored = subprocess.run(["git", "check-ignore", "-q", "memory_maps/polarization_affect/private/texts/fulltext/x.txt"], cwd=ROOT).returncode
    assert ignored == 0                                                              # where `pull` puts the files is ignored by git
    for f in (ROOT / "memory_maps").glob("*/texts.csv"):
        with f.open(encoding="utf-8", newline="") as h:
            assert max(len(v or "") for r in csv.DictReader(h) for v in r.values()) < 400, f      # a list, not the texts


def re_store(f):
    """a path that looks like a store of paper texts or PDFs"""
    import re
    return bool(re.search(r"(^|/)(pdfs|pdfs_user|texts_extra|more_texts|pool_texts|fulltext)/", f))
