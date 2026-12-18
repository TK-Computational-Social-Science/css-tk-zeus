#!/usr/bin/env python3
"""Full texts and PDFs of a map's papers. They are publishers' files and never go into git; what git holds is the list.

    python3 texts.py register <map> <work folder>     # write <map>/texts.csv from what the work folder holds
    python3 texts.py status <map>                     # what the list names, how far it covers the map, what is on this machine
    python3 texts.py pull <map> <store> [--pdf]       # copy the listed files from a store into <map>/private/texts/ and check each one

<map>/texts.csv has one line per paper with a text or a PDF: doi, paperId, title, source (how the text was got), shared
(yes = the text is in the shared store: openly available, may be passed on inside the project; no = it is in the private
store only, because it came through a subscription key or by hand, or because it is open but has no Semantic Scholar id
or is too short for the shared store), text_file, characters, sha1, pdf_file. The file names are paths inside a store.

A store is a folder, on this machine or as host:/folder (copied with rsync over ssh; MAP_TEXTS_RSH sets the ssh command,
for a jump host). There are two kinds and `pull` takes from either whatever it has:
  the shared store    fulltext/<paperId>.txt and fulltext/INDEX.csv, the layout of the literature-review workflow
  the private store   a copy of the work folder: texts_extra/, more_texts/, pdfs/, pdfs_user/
A work folder itself is a store too (its pool_texts/ stands for fulltext/).

What is pulled lands in <map>/private/texts/, which .gitignore keeps out of git. No model, no network besides the copy.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FIELDS = ["doi", "paperId", "title", "source", "shared", "text_file", "characters", "sha1", "pdf_file"]
CLOSED = re.compile(r"elsevier|with a key|pdf at hand|by hand", re.I)      # sources that are not openly available (as in pool_texts.py)
OPEN_AS = "fulltext"            # the name of the open texts' folder in a store; pool_texts/ in a work folder


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def pdf_addresses(work):
    """{name of a downloaded PDF: (doi, title)}: lit_search.py names a PDF by a hash of its address, and its tables keep the address"""
    out = {}

    def walk(o, doi="", title=""):
        if isinstance(o, dict):                                     # the address often sits one level below the paper (OpenAlex: best_oa_location)
            doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", str(o.get("doi") or "").strip().lower()) or doi
            title = " ".join(str(o.get("title") or o.get("display_name") or "").split()) or title
            u = o.get("pdf_url")
            if isinstance(u, str) and u:
                name = hashlib.sha1(u.encode()).hexdigest()[:16] + ".pdf"
                if doi or name not in out:                          # a table that knows the paper is not overwritten by one that does not
                    out[name] = (doi, title or out.get(name, ("", ""))[1])
            for v in o.values():
                walk(v, doi, title)
        elif isinstance(o, list):
            for v in o:
                walk(v, doi, title)
    for f in sorted(work.glob("cache/*.json")) + sorted(work.glob("out/**/*.json")):
        walk(read_json(f, None))
    return out


def register(work):
    """the lines of texts.csv for a work folder: every text and every PDF it holds, each under the paper it belongs to"""
    work, rows = Path(work), {}

    def row(doi, title=""):
        r = rows.setdefault(doi, dict.fromkeys(FIELDS, "")); r["doi"] = doi if doi.startswith("10.") else ""
        r["title"] = r["title"] or " ".join(str(title or "").split())
        return r
    for folder in ("texts_extra", "more_texts"):                    # as fetched; more_texts is the later fetch and wins
        for doi, v in read_json(work / folder / "index.json", {}).items():
            f = work / folder / str(v.get("file") or "")
            if f.is_file():
                row(doi.lower(), v.get("title")).update(source=v.get("source") or v.get("from") or "", shared="no", text_file=f"{folder}/{f.name}",
                                                        characters=f.stat().st_size, sha1=sha1(f))
    index = work / "pool_texts" / "INDEX.csv"
    if index.is_file():                                             # the open ones, under the names the literature-review workflow uses
        with index.open(encoding="utf-8", newline="") as h:
            for o in csv.DictReader(h):
                f = work / "pool_texts" / (re.sub(r"[^A-Za-z0-9._-]", "_", o["paperId"]) + ".txt")
                if f.is_file():
                    row(o["doi"].lower()).update(paperId=o["paperId"], source=o["source"], shared="yes", text_file=f"{OPEN_AS}/{f.name}",
                                                 characters=f.stat().st_size, sha1=sha1(f))
    by_hand = {u["file"]: u for u in read_json(work / "user_pdfs.json", [])}
    for f in sorted((work / "pdfs_user").glob("*.pdf")) if (work / "pdfs_user").is_dir() else []:
        u = by_hand.get(f.name, {}); r = row(str(u.get("doi") or f"pdfs_user/{f.name}").lower(), u.get("title"))
        r["pdf_file"] = f"pdfs_user/{f.name}"; r["source"] = r["source"] or "pdf fetched by hand"; r["shared"] = r["shared"] or "no"
    known = pdf_addresses(work) if (work / "pdfs").is_dir() else {}
    for f in sorted((work / "pdfs").glob("*.pdf")) if (work / "pdfs").is_dir() else []:
        doi, title = known.get(f.name, ("", ""))
        r = row(doi or f"pdfs/{f.name}", title); r["pdf_file"] = r["pdf_file"] or f"pdfs/{f.name}"; r["source"] = r["source"] or "open-access pdf"
    return sorted(rows.values(), key=lambda r: (not r["doi"], r["doi"], r["pdf_file"]))


def listed(map_folder):
    f = Path(map_folder) / "texts.csv"
    if not f.is_file():
        return []
    with f.open(encoding="utf-8", newline="") as h:
        return list(csv.DictReader(h))


def text(map_folder, doi):
    """the full text of a paper of the map when it has been pulled to this machine, else None"""
    for r in listed(map_folder):
        f = Path(map_folder) / "private" / "texts" / r["text_file"]
        if r["doi"] == str(doi).lower() and r["text_file"] and f.is_file():
            return f.read_text(encoding="utf-8", errors="replace")
    return None


def map_dois(map_folder):
    d = Path(map_folder); out = {str(e.get("doi") or "").lower() for e in read_json(d / "evidence.json", {}).get("evidence", [])}
    if (d / "added.jsonl").is_file():
        out |= {str(json.loads(x).get("doi") or "").lower() for x in (d / "added.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    return out - {""}


def status(map_folder):
    rows, here = listed(map_folder), Path(map_folder) / "private" / "texts"
    texts = [r for r in rows if r["text_file"]]; own = map_dois(map_folder)
    there = [r for r in texts if (here / r["text_file"]).is_file()]
    return {"papers listed": len(rows), "texts": len(texts), "texts that may be passed on": sum(r["shared"] == "yes" for r in texts),
            "texts in the private store only": sum(r["shared"] != "yes" for r in texts),
            "of them through a subscription key or by hand": sum(r["shared"] != "yes" and bool(CLOSED.search(r["source"]) or not r["source"].strip("?")) for r in texts),
            "PDFs": sum(bool(r["pdf_file"]) for r in rows),
            "PDFs not tied to a paper": sum(bool(r["pdf_file"]) and not r["doi"] for r in rows),
            "studies of the map": len(own), "of them with a text": len(own & {r["doi"] for r in texts}),
            "texts on this machine": len(there), "of them changed since they were listed": sum(sha1(here / r["text_file"]) != r["sha1"] for r in there)}


def pull(map_folder, store, pdf=False):
    """copy what the store has of the listed files into <map>/private/texts/; returns (copied, already here, not in this store, wrong content)"""
    here = Path(map_folder) / "private" / "texts"; here.mkdir(parents=True, exist_ok=True)
    want = [(r[k], r["sha1"] if k == "text_file" else "") for r in listed(map_folder) for k in (("text_file", "pdf_file") if pdf else ("text_file",)) if r[k]]
    had = sum((here / f).is_file() and (not s or sha1(here / f) == s) for f, s in want)
    todo = [f for f, s in want if not ((here / f).is_file() and (not s or sha1(here / f) == s))]
    if ":" in str(store) and not Path(store).exists():                                      # host:/folder
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as h:
            h.write("\n".join(todo) + "\n")
        try:
            cmd = ["rsync", "-a", "--ignore-missing-args", f"--files-from={h.name}"] + (["-e", os.environ["MAP_TEXTS_RSH"]] if os.environ.get("MAP_TEXTS_RSH") else [])
            subprocess.run(cmd + [str(store).rstrip("/") + "/", str(here) + "/"], check=True)
        finally:
            os.unlink(h.name)
    else:
        for f in todo:
            src = Path(store) / f
            if not src.is_file() and f.startswith(OPEN_AS + "/"):                             # a work folder keeps the open texts in pool_texts/
                src = Path(store) / "pool_texts" / f[len(OPEN_AS) + 1:]
            if src.is_file():
                (here / f).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, here / f)
    check = dict(want); got = [f for f in todo if (here / f).is_file()]
    wrong = [f for f in got if check[f] and sha1(here / f) != check[f]]
    for f in wrong:                                                                         # not the file that was listed: it does not stay
        (here / f).unlink()
    return len(got) - len(wrong), had, len(todo) - len(got), len(wrong)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="texts.py", description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=["register", "status", "pull"]); ap.add_argument("map"); ap.add_argument("where", nargs="?"); ap.add_argument("--pdf", action="store_true")
    a = ap.parse_args(argv)
    if a.what in ("register", "pull") and not a.where:
        ap.error(f"{a.what} needs a {'work folder' if a.what == 'register' else 'store'}")
    if a.what == "register":
        rows = register(a.where)
        with (Path(a.map) / "texts.csv").open("w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
        print(len(rows), "papers listed in", Path(a.map) / "texts.csv")
    elif a.what == "pull":
        print("copied {}, already here {}, not in this store {}, wrong content (removed) {}".format(*pull(a.map, a.where, a.pdf)))
    for k, v in status(a.map).items():
        print(f"{v:>7,}  {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
